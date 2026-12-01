from __future__ import annotations

from typing import TYPE_CHECKING

import wgpu

if TYPE_CHECKING:
  from camera import Camera
  from scene import Scene

class Renderer:
  """Owns the per-frame wgpu mechanics for a single render pass: the
  encoder/render_pass/submit dance and the depth-texture lifecycle. The
  depth texture (when depth_test=True) is created lazily and resized to
  match `target_texture`, so no separate Resize() call is needed."""

  def __init__ (self, device: wgpu.GPUDevice,
                depth_test: bool = False,
                clear_value: tuple[float, float, float, float] = (0, 0, 0, 1),
                depth_format: str = "depth24plus",
                sample_count: int = 1) -> None:
    """Stores the depth/clear configuration; the depth texture itself is
    created lazily on the first render call.

    Projeto 3: sample_count > 1 liga a amostragem multipla (MSAA). A cena
    e desenhada numa textura de cor multiamostrada (sample_count amostras
    por pixel) e, no fim do passo, a GPU faz o "resolve": calcula a media
    das amostras de cada pixel e grava na textura da janela. Todos os
    Pipelines usados precisam ser criados com o mesmo sample_count."""
    self.device = device
    self.sample_count = sample_count
    self._msaa_texture: wgpu.GPUTexture | None = None
    self._msaa_view: wgpu.GPUTextureView | None = None
    self.depth_test = depth_test
    self.clear_value = clear_value
    self.depth_format = depth_format
    self._depth_texture: wgpu.GPUTexture | None = None
    self._depth_view: wgpu.GPUTextureView | None = None

  def _ensure_depth_texture (self, size: tuple[int, int]) -> None:
    if not self.depth_test:
      return
    if self._depth_texture is not None and (self._depth_texture.width, self._depth_texture.height) == size:
      return
    if self._depth_texture is not None:
      self._depth_texture.destroy()
    self._depth_texture = self.device.create_texture(
      size=(size[0], size[1], 1), format=self.depth_format, usage=wgpu.TextureUsage.RENDER_ATTACHMENT,
      sample_count=self.sample_count,
    )
    self._depth_view = self._depth_texture.create_view()

  def _ensure_msaa_texture (self, size: tuple[int, int], fmt: str) -> None:
    """Projeto 3: cria (ou recria, se a janela mudou de tamanho) a textura
    de cor multiamostrada onde a cena e de fato desenhada."""
    if self.sample_count <= 1:
      return
    if self._msaa_texture is not None and (self._msaa_texture.width, self._msaa_texture.height) == size:
      return
    if self._msaa_texture is not None:
      self._msaa_texture.destroy()
    self._msaa_texture = self.device.create_texture(
      size=(size[0], size[1], 1), format=fmt, usage=wgpu.TextureUsage.RENDER_ATTACHMENT,
      sample_count=self.sample_count,
    )
    self._msaa_view = self._msaa_texture.create_view()

  def render (self, target_texture: wgpu.GPUTexture, scene: Scene, camera: Camera) -> None:
    """Encodes and submits one render pass into `target_texture` (clearing
    it, and the depth buffer if depth_test is set), rendering `scene`
    through `camera`. Resizes the depth texture as needed to match
    `target_texture` - call once per frame, no separate resize wiring
    needed."""
    size = (target_texture.width, target_texture.height)
    self._ensure_depth_texture(size)
    self._ensure_msaa_texture(size, target_texture.format)

    encoder = self.device.create_command_encoder()

    depth_stencil_attachment = None
    if self.depth_test:
      depth_stencil_attachment = {
        "view": self._depth_view, "depth_clear_value": 1.0,
        "depth_load_op": "clear", "depth_store_op": "store",
      }

    if self.sample_count > 1:
      # desenha na textura multiamostrada; resolve_target recebe a media
      color_attachment = {
        "view": self._msaa_view, "resolve_target": target_texture.create_view(),
        "clear_value": self.clear_value, "load_op": "clear", "store_op": "discard",
      }
    else:
      color_attachment = {
        "view": target_texture.create_view(), "clear_value": self.clear_value,
        "load_op": "clear", "store_op": "store",
      }
    render_pass = encoder.begin_render_pass(
      color_attachments=[color_attachment],
      depth_stencil_attachment=depth_stencil_attachment,
    )
    from state import State
    st = State(camera, self.device, render_pass, size)
    scene.render(st)
    # a travessia so montou as linhas na CPU; um write_buffer por shader,
    # aqui, antes do submit (write_buffer esta na fila, o draw no encoder)
    for shd in st.get_matrix_shaders():
      shd.flush_matrices()
    render_pass.end()
    self.device.queue.submit([encoder.finish()])
