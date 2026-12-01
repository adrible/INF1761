from __future__ import annotations

import wgpu

from node import *
from mesh import *
from phongmaterial import *
from transform import *
from cube import Cube
from sphere import Sphere
import os
from luxor.luxorengine import *

class Luxor:
  """Builds the Luxo-lamp scene graph (base, arm segments, head, bulb) as
  nested Nodes, plus the matching LuxorEngine that animates it."""

  def __init__ (self, device: wgpu.GPUDevice, mesh_dir: str = "../../meshes/luxor") -> None:
    """Load meshes/materials, build the Node hierarchy (self.node the
    root, self.light_node the bulb), and construct the matching
    LuxorEngine.

    Projeto 3: mesh_dir indica a pasta com os .msh da luminaria (antes o
    caminho era fixo e relativo a pasta onde o programa era executado)."""
    import os
    def msh (name: str) -> str:
      return os.path.join(mesh_dir, name + ".msh")
    red = PhongMaterial(1.0,0.0,0.0)
    white = PhongMaterial(1.0,1.0,1.0)
    self.materials = [red, white]
    trf_all = Transform()
    trf_base = Transform()
    trf_haste1 = Transform()
    trf_haste2 = Transform()
    trf_haste3 = Transform()
    trf_cupula = Transform()
    trf_lampada = Transform()
    trf_haste1.translate(0.0,4.0,0.0)
    trf_haste2.translate(0.0,17.15,0.0)
    trf_haste3.translate(0.0,16.78,0.0)
    trf_cupula.translate(0.0,18.12,0.0)
    trf_lampada.translate(0.0,8.4,9.0)

    if os.path.exists(msh("haste1")):
      # modelo original (malhas .msh do codigo-base)
      base_a = Mesh(device, msh("base_a"))
      base_b = Mesh(device, msh("base_b"))
      haste1 = Mesh(device, msh("haste1"))
      haste2 = Mesh(device, msh("haste2"))
      haste3_a = Mesh(device, msh("haste3_a"))
      haste3_b = Mesh(device, msh("haste3_b"))
      cupula_a = Mesh(device, msh("cupula_a"))
      cupula_b = Mesh(device, msh("cupula_b"))
      lampada = Mesh(device, msh("lampada"))
      p_base = [Node(None, None, shps=[base_a, base_b])]
      p_haste1 = [Node(None, None, shps=[haste1])]
      p_haste2 = [Node(None, None, shps=[haste2])]
      p_haste3 = [Node(None, None, shps=[haste3_a, haste3_b])]
      p_cupula = [Node(None, None, shps=[cupula_a, cupula_b])]
      p_lampada = [Node(None, None, shps=[lampada])]
    else:
      # Projeto 3: sem os .msh, monta a MESMA hierarquia com cubos e
      # esferas. Cada peca e um no-folha com sua propria transformacao de
      # "forma" (posicao/escala da peca dentro do sistema da junta), entao
      # as transformacoes animadas (trf_haste1, ...) continuam as mesmas.
      # Cube: x,z em [-0.5,0.5] e y em [0,1]; Sphere: raio 1 na origem.
      print("AVISO: malhas .msh nao encontradas em", mesh_dir,
            "- usando luminaria feita com cubos e esferas.")
      cube = Cube(device)
      sphere = Sphere(device, 24, 24)
      def part (shape, x, y, z, sx, sy, sz, apps=None):
        t = Transform()
        t.translate(x, y, z)
        t.scale(sx, sy, sz)
        return Node(None, t, apps or [], shps=[shape])
      p_base = [part(cube, 0.0, 0.0, 0.0, 14.0, 3.0, 14.0),     # disco da base
                part(sphere, 0.0, 4.0, 0.0, 1.8, 1.8, 1.8)]     # junta 1
      p_haste1 = [part(cube, 0.0, 0.0, 0.0, 1.6, 17.15, 1.6)]
      p_haste2 = [part(sphere, 0.0, 0.0, 0.0, 1.6, 1.6, 1.6),   # junta 2
                  part(cube, 0.0, 0.0, 0.0, 1.6, 16.78, 1.6)]
      p_haste3 = [part(sphere, 0.0, 0.0, 0.0, 1.6, 1.6, 1.6),   # junta 3
                  part(cube, 0.0, 0.0, 0.0, 1.6, 18.12, 1.6)]
      p_cupula = [part(sphere, 0.0, 0.0, 0.0, 1.6, 1.6, 1.6),   # junta 4
                  part(cube, 0.0, 0.0, 0.0, 1.6, 8.4, 1.6),     # pescoco
                  part(sphere, 0.0, 8.4, 4.5, 4.5, 4.5, 5.0)]   # cupula
      p_lampada = [part(sphere, 0.0, 0.0, 0.0, 2.6, 2.6, 2.6, [white])]

    self.light_node = Node(None,trf_lampada,[white],nodes=p_lampada)
    self.node = Node(None,trf_all,[red],
                     nodes = [
                               Node(None,trf_base,nodes=p_base+[
                                 Node(None,trf_haste1,nodes=p_haste1+[
                                   Node(None,trf_haste2,nodes=p_haste2+[
                                     Node(None,trf_haste3,nodes=p_haste3+[
                                       Node(None,trf_cupula,nodes=p_cupula+[
                                         self.light_node
                                       ])
                                     ])
                                   ])
                                 ])
                               ])
                             ]
                    )
    self.engine = LuxorEngine(trf_all,trf_base,trf_haste1,trf_haste2,trf_haste3,trf_cupula,trf_lampada)

  def get_node (self) -> Node:
    return self.node

  def get_light_node (self) -> Node:
    return self.light_node

  def get_engine (self) -> LuxorEngine:
    return self.engine

  def get_materials (self) -> list[PhongMaterial]:
    """Returns every Material this Luxor lamp uses, so the caller can
    shader.add_material(...) each of them once its Shader exists."""
    return self.materials