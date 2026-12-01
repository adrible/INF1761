// Projeto 3 - reflexão de ambiente (environment mapping com cubemap).
//
// Ideia: para cada fragmento, calcula-se o vetor de visão v (do fragmento
// para o olho) e o reflete em torno da normal: r = reflect(-v, n).
// A cor refletida é simplesmente a cor do cubemap na direção r.
// Como tudo está em espaço do mundo, r já pode ser usado direto para
// amostrar o cubemap (que também está "no mundo", centrado no infinito).
//
// A cor final mistura o Phong normal com a reflexão. A mistura usa uma
// aproximação de Fresnel (Schlick): em ângulos rasantes o objeto reflete
// mais, olhando de frente reflete menos - como num objeto metálico/vidrado.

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
  reflectivity: f32,            // refletividade olhando de frente (F0)
}
@group(0) @binding(0) var<uniform> global: Global;

struct Material {
  base_color: vec3<f32>,
  opacity: f32,
  specular_color: vec3<f32>,
  shininess: f32,
}
@group(2) @binding(0) var<uniform> material: Material;

@group(3) @binding(0) var env_texture: texture_cube<f32>;
@group(3) @binding(1) var env_sampler: sampler;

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
  let n = normalize(in.normal);
  let v = normalize(global.camera_position.xyz - in.position);
  let base = material.base_color;

  // Phong (igual ao phong.wgsl)
  var color = base * global.light_ambient;
  color += point_light(base, n, v, in.position, global.light_position.xyz,
                       global.light_diffuse, global.light_specular);
  let d = length(global.light2_position.xyz - in.position) / global.light2_range;
  let att = 1.0 / (1.0 + d * d);
  color += att * point_light(base, n, v, in.position, global.light2_position.xyz,
                             global.light2_color, global.light2_color);

  // reflexão do ambiente
  let r = reflect(-v, n);
  let env = textureSample(env_texture, env_sampler, r).rgb;

  // Fresnel de Schlick: F = F0 + (1 - F0) (1 - cos)^5
  let cos_theta = clamp(dot(n, v), 0.0, 1.0);
  let f0 = global.reflectivity;
  let fresnel = f0 + (1.0 - f0) * pow(1.0 - cos_theta, 5.0);

  let final_color = mix(color, env, fresnel);
  return vec4<f32>(final_color, material.opacity);
}
