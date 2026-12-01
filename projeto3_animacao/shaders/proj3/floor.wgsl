// Projeto 3 - chão xadrez procedural (mesma iluminação do phong.wgsl).
//
// A cor do xadrez é calculada a partir da posição (x, z) do fragmento no
// mundo, sem textura. As bordas das casas são arestas "duras" e, vistas de
// longe e em ângulo rasante, mostram bem o serrilhado: é aqui que a
// amostragem múltipla (MSAA) faz mais diferença nos screenshots.

struct Matrix {
  vertex: mat4x4<f32>,
  normal: mat4x4<f32>,
}
@group(1) @binding(0) var<storage, read> matrix: array<Matrix>;

struct Global {
  projection: mat4x4<f32>,
  light_ambient: vec3<f32>,
  light_diffuse: vec3<f32>,
  light_specular: vec3<f32>,
  light_position: vec4<f32>,
  camera_position: vec4<f32>,
  light2_position: vec4<f32>,
  light2_color: vec3<f32>,
  light2_range: f32,
  tile_size: f32,               // tamanho de cada casa do xadrez
}
@group(0) @binding(0) var<uniform> global: Global;

struct Material {
  base_color: vec3<f32>,
  opacity: f32,
  specular_color: vec3<f32>,
  shininess: f32,
}
@group(2) @binding(0) var<uniform> material: Material;

struct VertexOutput {
  @builtin(position) clip_position: vec4<f32>,
  @location(0) normal: vec3<f32>,
  @location(1) position: vec3<f32>,
}

@vertex
fn vs_main(
  @builtin(instance_index) instance_index: u32,
  @location(0) coord: vec3<f32>,
  @location(1) normal: vec3<f32>
) -> VertexOutput {
  let m = matrix[instance_index];
  let p = (m.vertex * vec4<f32>(coord, 1.0)).xyz;
  var out: VertexOutput;
  out.normal = (m.normal * vec4<f32>(normal, 0.0)).xyz;
  out.position = p;
  out.clip_position = global.projection * vec4<f32>(p, 1.0);
  return out;
}

fn point_light(base: vec3<f32>, n: vec3<f32>, v: vec3<f32>, p: vec3<f32>,
               lpos: vec3<f32>, ldif: vec3<f32>, lspe: vec3<f32>) -> vec3<f32> {
  let l = normalize(lpos - p);
  let ndotl = max(dot(n, l), 0.0);
  if (ndotl <= 0.0) {
    return vec3<f32>(0.0);
  }
  let r = reflect(-l, n);
  let spec = pow(max(dot(r, v), 0.0), material.shininess);
  return base * ldif * ndotl + material.specular_color * lspe * spec;
}

@fragment
fn fs_main(in: VertexOutput) -> @location(0) vec4<f32> {
  // casa clara ou escura conforme a paridade de floor(x) + floor(z)
  let cell = floor(in.position.xz / global.tile_size);
  let par = (i32(cell.x) + i32(cell.y)) & 1;
  var base = material.base_color;
  if (par == 1) {
    base = base * 0.35;
  }

  let n = normalize(in.normal);
  let v = normalize(global.camera_position.xyz - in.position);

  var color = base * global.light_ambient;
  color += point_light(base, n, v, in.position, global.light_position.xyz,
                       global.light_diffuse, global.light_specular);

  let d = length(global.light2_position.xyz - in.position) / global.light2_range;
  let att = 1.0 / (1.0 + d * d);
  color += att * point_light(base, n, v, in.position, global.light2_position.xyz,
                             global.light2_color, global.light2_color);

  return vec4<f32>(color, material.opacity);
}
