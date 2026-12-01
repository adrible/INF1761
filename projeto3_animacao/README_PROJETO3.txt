PROJETO 3 - ANIMAÇÃO E TÉCNICAS DE RENDERIZAÇÃO (INF1761)

Feito a partir do framework do Projeto 2 (pasta python/).

O que tem:
- Cena base: chão xadrez, mesa, cubo, esferas; duas luzes pontuais
  (uma fixa no alto, outra na lâmpada da luminária, que se move com ela).
- Técnica de fidelidade: amostragem múltipla (MSAA x4).
- Luminária (Luxor) com movimento novo: pirueta de bailarina.
- Reflexão de ambiente (cubemap) nas esferas cromada e dourada + fundo (skybox).

Arquivos novos/alterados:
- python/main_proj3.py                (programa principal)
- python/renderer.py                  (suporte a MSAA: sample_count + resolve)
- python/luxor/luxorengine.py         (animação nova: create_pirouette_animation)
- python/luxor/luxor.py               (pasta das malhas configurável)
- python/luxor/animation.py           (correção: sobra de dt não inicia a próxima execução)
- shaders/proj3/phong.wgsl            (Phong por fragmento, 2 luzes pontuais, espaço do mundo)
- shaders/proj3/floor.wgsl            (chão xadrez procedural)
- shaders/proj3/envmap.wgsl           (reflexão de ambiente + Fresnel de Schlick)
- shaders/proj3/skybox.wgsl           (fundo com o cubemap)
- tools/gerar_ambiente.py             (gera textures/ambiente.png)

ANTES DE RODAR:
  Copie os arquivos .msh da luminária (base_a, base_b, haste1, haste2,
  haste3_a, haste3_b, cupula_a, cupula_b, lampada) do código-base da
  disciplina para a pasta  meshes/luxor/  deste projeto.
  Sem eles o programa roda, mas sem a luminária (aparece um aviso).

Execução (terminal na pasta python):
  py -m pip install -r ..\requirements.txt
  py main_proj3.py              MSAA x4
  py main_proj3.py --msaa 1     sem MSAA (para comparar)
  py main_proj3.py --fps 1000   sem limite de fps (medir desempenho)

Teclas: P = pirueta | A = liga/desliga pirueta automática | Q = sair
Mouse: arcball.
O console imprime fps e ms/quadro a cada 2 s.
