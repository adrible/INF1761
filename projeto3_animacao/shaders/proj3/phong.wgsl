// Projeto 3 - iluminação de Phong por fragmento, em espaço do MUNDO.
//
// Duas fontes de luz pontuais:
//  - luz 1: a "light" do framework (PointLight fixa no alto da sala);
//  - luz 2: a lâmpada da luminária; a posição é atualizada a cada quadro
//    pelo main_proj3.py (set_value), então ela acompanha a animação.
// A luz 2 tem atenuação com a distância (é uma lâmpada pequena).

struct Matrix {
  vertex: mat4x4<f32>,   // modelo -> mundo (shader em espaço do mundo)
  normal: mat4x4<f32>,   // inversa transposta de "vertex"
}
@group(1) @binding(0) var<storage, read> matrix: array<Matrix>;

struct Global {
  projection: mat4x4<f32>,      // projeção * view
  light_ambient: vec3<f32>,
  light_diffuse: vec3<f32>,
  light_specular: vec3<f32>,
  light_position: vec4<f32>,    // luz 1, no mundo
  camera_position: vec4<f32>,   // olho, no mundo
  light2_position: vec4<f32>,   // luz 2 (lâmpada), no mundo
  light2_color: vec3<f32>,
  light2_range: f32,            // distância em que a luz 2 cai pela metade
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

// Contribuição difusa + especular de uma luz pontual.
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
  let n = normalize(in.normal);
  let v = normalize(global.camera_position.xyz - in.position);
  let base = material.base_color;

  var color = base * global.light_ambient;
  color += point_light(base, n, v, in.position, global.light_position.xyz,
                       global.light_diffuse, global.light_specular);

  // luz 2 com atenuação 1 / (1 + (d/range)^2)
  let d = length(global.light2_position.xyz - in.position) / global.light2_range;
  let att = 1.0 / (1.0 + d * d);
  color += att * point_light(base, n, v, in.position, global.light2_position.xyz,
                             global.light2_color, global.light2_color);

  return vec4<f32>(color, material.opacity);
}
