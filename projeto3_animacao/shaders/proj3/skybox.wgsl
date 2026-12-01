// Projeto 3 - fundo (skybox) desenhado com o mesmo cubemap da reflexão.
//
// O cubo unitário é recentrado no olho a cada quadro (SkyBoxTransform),
// então a posição de cada vértice relativa ao olho é a direção de
// amostragem do cubemap. Fazendo clip.z = clip.w, a profundidade após a
// divisão perspectiva vale 1.0 (o máximo): o fundo fica sempre atrás de
// tudo. O pipeline usa depth_compare "less-equal" e não escreve no
// depth buffer.

struct Matrix {
  vertex: mat4x4<f32>,
}
@group(1) @binding(0) var<storage, read> matrix: array<Matrix>;

struct Global {
  projection: mat4x4<f32>,
  camera_position: vec4<f32>,
}
@group(0) @binding(0) var<uniform> global: Global;

@group(3) @binding(0) var env_texture: texture_cube<f32>;
@group(3) @binding(1) var env_sampler: sampler;

struct VertexOutput {
  @builtin(position) clip_position: vec4<f32>,
  @location(0) direction: vec3<f32>,
}

@vertex
fn vs_main(
  @builtin(instance_index) instance_index: u32,
  @location(0) coord: vec3<f32>
) -> VertexOutput {
  let m = matrix[instance_index];
  let p = (m.vertex * vec4<f32>(coord, 1.0)).xyz;
  var out: VertexOutput;
  out.direction = p - global.camera_position.xyz;
  let clip = global.projection * vec4<f32>(p, 1.0);
  out.clip_position = clip.xyww;
  return out;
}

@fragment
fn fs_main(in: VertexOutput) -> @location(0) vec4<f32> {
  let c = textureSample(env_texture, env_sampler, normalize(in.direction)).rgb;
  return vec4<f32>(c, 1.0);
}
