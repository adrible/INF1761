"""INF1761 - Projeto 3: Animação e Técnicas de renderização.

Cena base: sala com chão xadrez, mesa, objetos simples e duas luzes
pontuais (uma fixa no alto e a lâmpada da luminária).
Técnica de fidelidade: amostragem múltipla (MSAA).
Técnicas adicionais:
  - luminária (Luxor) com movimento novo: pirueta de bailarina;
  - reflexão de ambiente (cubemap) em esferas "cromadas" + skybox.

Uso (na pasta python):
  py main_proj3.py              -> MSAA com 4 amostras (padrão)
  py main_proj3.py --msaa 1     -> sem MSAA (para comparar no relatório)
  py main_proj3.py --fps 1000   -> libera o limite de 60 fps (medir desempenho)

Teclas:
  P  pirueta da luminária
  A  liga/desliga a pirueta automática (útil para gravar o vídeo)
  Q  fecha a janela
  mouse: arcball (gira a câmera em torno da mesa)
"""
from pathlib import Path
import sys
import time
from typing import Any

import wgpu
import graphics_math as gm
from rendercanvas.glfw import RenderCanvas, loop

from camera3d import Camera3D
from pointlight import PointLight
from shader import Shader
from pipeline import Pipeline
from phongmaterial import PhongMaterial
from transform import Transform
from node import Node
from scene import Scene
from renderer import Renderer
from cube import Cube
from sphere import Sphere
from skybox import SkyBox, SkyBoxTransform
from texcube import TexCube
from sampler import Sampler
from textureset import TextureSet
from luxor.luxor import Luxor


# ------------------------------------------------------------------
# Parâmetros de linha de comando
# ------------------------------------------------------------------
def arg_value(name: str, default: int) -> int:
    if name in sys.argv:
        return int(sys.argv[sys.argv.index(name) + 1])
    return default


SAMPLE_COUNT = arg_value("--msaa", 4)   # 1 = sem MSAA; WebGPU aceita 1 ou 4
MAX_FPS = arg_value("--fps", 60)

BASE_DIR = Path(__file__).resolve().parent.parent
SHADER_DIR = BASE_DIR / "shaders" / "proj3"
TEXTURE_DIR = BASE_DIR / "textures"
MESH_DIR = BASE_DIR / "meshes" / "luxor"

# posição e escala da luminária sobre a mesa (a malha original tem ~56
# unidades de altura; com escala 0.02 fica com ~1.1 de altura)
LAMP_POS = (1.25, 2.45, 0.75)
LAMP_SCALE = 0.02

canvas = None
device = None
context = None
renderer = None
camera = None
scene = None
luxor = None
lit_shaders: list[Shader] = []

auto_play = True
idle_time = 0.0
last_time = None
fps_frames = 0
fps_time = 0.0


def transform(x, y, z, sx, sy, sz):
    t = Transform()
    t.translate(x, y, z)
    t.scale(sx, sy, sz)
    return t


# buffers de vértice: slot 0 = coord, slot 1 = normal (Cube/Sphere/Mesh)
VB_COORD_NORMAL = [
    {"array_stride": 3 * 4, "step_mode": "vertex",
     "attributes": [{"format": "float32x3", "offset": 0, "var_name": "coord"}]},
    {"array_stride": 3 * 4, "step_mode": "vertex",
     "attributes": [{"format": "float32x3", "offset": 0, "var_name": "normal"}]},
]
VB_COORD = VB_COORD_NORMAL[:1]

MULTISAMPLE = {"count": SAMPLE_COUNT}


def make_lit_shader(device, filename, light, target_format, **extra):
    """Cria Shader + Pipeline de um dos shaders iluminados (espaço do mundo)
    e já define os valores globais que eles declaram."""
    shader = Shader(device, str(SHADER_DIR / filename), light=light, space="world")
    shader.set_vertex_buffers(VB_COORD_NORMAL)
    pipeline = Pipeline(shader, target_format,
                        primitive={"cull_mode": "back"},
                        multisample=MULTISAMPLE)
    shader.set_value("light2_position", gm.vec4(LAMP_POS[0], LAMP_POS[1] + 1.0, LAMP_POS[2], 1.0))
    shader.set_value("light2_color", gm.vec3(1.0, 0.85, 0.55))   # luz quente
    shader.set_value("light2_range", 1.5)
    for name, value in extra.items():
        shader.set_value(name, value)
    lit_shaders.append(shader)
    return shader, pipeline


def initialize(device, target_format):
    global camera, scene, luxor

    # --- câmera + arcball -------------------------------------------
    camera = Camera3D(6.5, 5.0, 7.5)
    camera.set_center(0.0, 1.8, 0.0)
    arcball = camera.create_arcball()
    arcball.attach(canvas)

    # --- luz 1: pontual, fixa no alto --------------------------------
    light = PointLight(-2.0, 7.0, 4.0, space="world")
    light.set_ambient(0.10, 0.10, 0.12)
    light.set_diffuse(0.85, 0.85, 0.85)
    light.set_specular(0.9, 0.9, 0.9)

    # --- shaders / pipelines -----------------------------------------
    phong, phong_pipeline = make_lit_shader(device, "phong.wgsl", light, target_format)
    floor, floor_pipeline = make_lit_shader(device, "floor.wgsl", light, target_format,
                                            tile_size=1.0)
    envmap, envmap_pipeline = make_lit_shader(device, "envmap.wgsl", light, target_format,
                                              reflectivity=0.6)

    sky = Shader(device, str(SHADER_DIR / "skybox.wgsl"), light=None, space="world")
    sky.set_vertex_buffers(VB_COORD)
    sky_pipeline = Pipeline(
        sky, target_format,
        primitive={"cull_mode": "none"},           # vemos o cubo por dentro
        depth_stencil={"depth_write_enabled": False, "depth_compare": "less-equal"},
        multisample=MULTISAMPLE,
    )

    # --- cubemap do ambiente (gerado por tools/gerar_ambiente.py) -----
    env_cube = TexCube(device, "env_texture", str(TEXTURE_DIR / "ambiente.png"))
    env_sampler = Sampler(device, "env_sampler",
                          address_mode_u="clamp-to-edge", address_mode_v="clamp-to-edge")
    sky_ts = TextureSet([env_cube, env_sampler])
    env_ts = TextureSet([env_cube, env_sampler])
    sky.add_texture_set(sky_ts)
    envmap.add_texture_set(env_ts)

    # --- materiais (cada shader registra os seus) ---------------------
    branco = PhongMaterial(0.85, 0.85, 0.85)
    vermelho = PhongMaterial(1.00, 0.25, 0.25)
    azul = PhongMaterial(0.25, 0.45, 1.00)
    for m in (branco, vermelho, azul):
        phong.add_material(m)

    chao_mat = PhongMaterial(0.9, 0.9, 0.85)
    floor.add_material(chao_mat)

    cromado = PhongMaterial(0.75, 0.75, 0.80)
    dourado = PhongMaterial(0.95, 0.70, 0.25)
    for m in (cromado, dourado):
        envmap.add_material(m)

    # --- formas -------------------------------------------------------
    cube = Cube(device)
    sphere = Sphere(device, 48, 48)
    skybox = SkyBox(device)

    # --- fundo (desenhado primeiro) -----------------------------------
    fundo = Node(pipeline=sky_pipeline, trf=SkyBoxTransform(),
                 apps=[sky_ts], shps=[skybox])

    # --- chão ---------------------------------------------------------
    chao = Node(pipeline=floor_pipeline,
                trf=transform(0.0, -0.1, 0.0, 16.0, 0.1, 16.0),
                apps=[chao_mat], shps=[cube])

    # --- mesa (cubo do código-base: x,z em [-0.5,0.5], y em [0,1]) -----
    tampo = Node(trf=transform(0.0, 2.20, 0.0, 4.0, 0.25, 3.0), shps=[cube])
    pernas = [Node(trf=transform(x, 0.0, z, 0.25, 2.20, 0.25), shps=[cube])
              for x in (-1.75, 1.75) for z in (-1.25, 1.25)]
    mesa = Node(apps=[branco], nodes=[tampo] + pernas)

    # --- objetos sobre a mesa -----------------------------------------
    bloco = Node(trf=transform(-0.55, 2.45, 0.20, 1.40, 0.50, 1.00),
                 apps=[azul], shps=[cube])
    esfera_vermelha = Node(trf=transform(0.70, 2.97, -0.65, 0.52, 0.52, 0.52),
                           apps=[vermelho], shps=[sphere])
    # esferas com reflexão de ambiente
    esfera_cromada = Node(pipeline=envmap_pipeline,
                          trf=transform(-0.55, 3.33, 0.20, 0.38, 0.38, 0.38),
                          apps=[cromado, env_ts], shps=[sphere])
    esfera_dourada = Node(pipeline=envmap_pipeline,
                          trf=transform(-3.2, 0.9, 1.8, 0.9, 0.9, 0.9),
                          apps=[dourado, env_ts], shps=[sphere])

    nodes = [fundo, chao, mesa, bloco, esfera_vermelha, esfera_cromada, esfera_dourada]

    # --- luminária (Luxor) --------------------------------------------
    try:
        luxor = Luxor(device, str(MESH_DIR))
    except FileNotFoundError as e:
        luxor = None
        print("AVISO: malhas da luminária não encontradas em", MESH_DIR)
        print("       copie os .msh do código-base da disciplina para essa pasta.")
        print("      ", e)
    if luxor is not None:
        for m in luxor.get_materials():
            phong.add_material(m)
        lamp_trf = Transform()
        lamp_trf.translate(*LAMP_POS)
        lamp_trf.rotate(-30.0, 0.0, 1.0, 0.0)   # vira um pouco para a câmera
        lamp_trf.scale(LAMP_SCALE, LAMP_SCALE, LAMP_SCALE)
        nodes.append(Node(trf=lamp_trf, nodes=[luxor.get_node()]))

    root = Node(pipeline=phong_pipeline, nodes=nodes)
    scene = Scene(root)
    if luxor is not None:
        scene.add_engine(luxor.get_engine())


def update_lamp_light():
    """A luz 2 fica na lâmpada: a cada quadro pega a posição da lâmpada
    no mundo (matriz de modelo acumulada no grafo de cena) e repassa aos
    shaders iluminados."""
    if luxor is None:
        return
    model = luxor.get_light_node().get_model_matrix()
    p = model @ gm.vec4(0.0, 0.0, 0.0, 1.0)
    pos = gm.vec4(float(p[0]), float(p[1]), float(p[2]), 1.0)
    for shd in lit_shaders:
        shd.set_value("light2_position", pos)


def draw():
    global last_time, idle_time, fps_frames, fps_time
    now = time.perf_counter()
    dt = 0.0 if last_time is None else min(now - last_time, 0.1)
    last_time = now

    # pirueta automática: depois de 1.5 s parada, pula de novo
    if luxor is not None and auto_play:
        engine = luxor.get_engine()
        if engine.is_busy():
            idle_time = 0.0
        else:
            idle_time += dt
            if idle_time > 1.5:
                engine.pirouette()

    scene.update(dt)
    update_lamp_light()

    target_texture = context.get_current_texture()
    renderer.render(target_texture, scene, camera)

    # desempenho (para o relatório): média de fps a cada 2 s
    fps_frames += 1
    fps_time += dt
    if fps_time >= 2.0:
        print(f"MSAA x{SAMPLE_COUNT}: {fps_frames / fps_time:.1f} fps "
              f"({1000.0 * fps_time / fps_frames:.2f} ms/quadro)")
        fps_frames = 0
        fps_time = 0.0


def on_key(event: Any):
    global auto_play
    key = event["key"].lower()
    if key == "q":
        canvas.close()
    elif key == "p" and luxor is not None:
        luxor.get_engine().pirouette()
    elif key == "a":
        auto_play = not auto_play
        print("pirueta automática:", "ligada" if auto_play else "desligada")


def main():
    global canvas, device, context, renderer

    canvas = RenderCanvas(
        size=(960, 720),
        title=f"Projeto 3 - Luminaria, reflexao de ambiente, MSAA x{SAMPLE_COUNT}",
        update_mode="continuous",
        max_fps=MAX_FPS,
    )

    adapter = wgpu.gpu.request_adapter_sync()
    device = adapter.request_device_sync()

    context = canvas.get_context("wgpu")
    target_format = context.get_preferred_format(device.adapter)
    context.configure(device=device, format=target_format)

    renderer = Renderer(
        device,
        depth_test=True,
        clear_value=(0.0, 0.0, 0.0, 1.0),
        sample_count=SAMPLE_COUNT,
    )

    initialize(device, target_format)

    canvas.add_event_handler(on_key, "key_down")
    canvas.request_draw(draw)
    loop.run()


if __name__ == "__main__":
    main()
