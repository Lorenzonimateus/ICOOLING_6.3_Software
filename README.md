# iCOOLING 6.3: análise térmica de moldes de injecção com PyAnsys

Análise térmica em regime estacionário de um molde de injecção com os seus
circuitos de refrigeração, corrida no Ansys 2025 R2 (SpaceClaim, Mechanical,
Fluent) através do PyAnsys.

Autor: Nelson Mateus Lorenzoni, STAR Institute.

## Pastas

```
ICOOLING_6.3_Software/
  icooling.py     janela de arranque: abrir este ficheiro
  geometria/      os moldes: uma pasta por molde com o seu CAD (e, se existirem, ficheiros de circuitos e de caso)
  simulacoes/     escrita pelo software: tudo o que o Ansys escreve, uma pasta por corrida
  resultados/     escrita pelo software: os ficheiros de resultados, uma pasta por corrida
  codigo/         o código (não é preciso abrir)
```

| Pasta | Conteúdo |
|---|---|
| `geometria/<molde>/` | CAD do molde (`.scdoc`) e, opcionalmente, os desenhos dos circuitos do macho e da cavidade (`.igs`) e ficheiros de caso (`.toml`: condições de fronteira, valores do processo, opções). `geometria/materiais/` tem a base de dados de aços `Acos_Simoldes.xml`. |
| `simulacoes/<corrida>/` | Ficheiros do SpaceClaim, do Mechanical e do Fluent da corrida: cópias do CAD, selecção de faces, projecto do Mechanical, malhas e casos do Fluent, registos, ficheiros de saída do Ansys e `case.toml`. |
| `resultados/<corrida>/` | `summary.md` (entradas, circuitos, temperaturas das superfícies, balanço de energia, critérios, tempos), tabelas de temperatura nos nós `T_*_molding_surface.csv`, tabelas de fluxo de calor `THF_*.csv`, os desenhos dos circuitos usados (`*.igs`), `results.json`, `case.toml`, `run.log`. |
| `codigo/` | `python/` modelo térmico, `limpeza/` limpeza do CAD do molde antes da simulação, `geometria/` selecção de faces, circuitos a partir do CAD e preparação de STEP (scripts do SpaceClaim), `malha/` parâmetros da malha, `solver/` Mechanical e Fluent, `pyansys/` corre as análises e escreve os resultados, `default_case.toml` (os valores com que a janela abre), ficheiros de requisitos. |

Cada corrida tem o nome `<nome do caso>_<análise>_<data>_<hora>`, igual em
`simulacoes/` e `resultados/`.

## As análises

1. Os circuitos de refrigeração vêm de dois desenhos IGES, macho e cavidade.
   Quando o caso não os indica, são desenhados a partir do CAD do molde (ver
   "Circuitos de refrigeração a partir do CAD" mais abaixo).
   O modelo térmico em Python lê-os através do SpaceClaim, reparte o caudal total
   pelos circuitos, calcula o coeficiente de convecção h de cada circuito e o
   calor que a peça de plástico traz às superfícies moldantes do macho e da
   cavidade. O caudal é repartido com a mesma perda de carga em todos os
   circuitos; h é calculado segmento a segmento, cada um com o seu diâmetro:
   Dittus-Boelter para Re >= 10 000, Gnielinski (factor de atrito de Petukhov)
   para 2 300 < Re < 10 000 e Nu = 3,66 abaixo, com média pesada pela área
   molhada; o calor da peça é dividido em partes iguais entre macho e cavidade.
2. O SpaceClaim, sem interface gráfica, limpa o CAD do molde (`codigo/limpeza/`:
   ficam só as peças a simular) e selecciona as faces (superfícies moldantes,
   paredes dos canais de cada circuito, faces em contacto com o ar para a
   convecção natural).
3. Um de três solvers calcula as temperaturas do molde:

| Análise | Opção | O que resolve |
|---|---|---|
| PyMechanical | `--mechanical` | Mechanical embebido no Python: aço, com o h do modelo térmico nas paredes dos canais. |
| PyFluent, só aço | `--fluent-steel` | O mesmo problema no Fluent. |
| PyFluent com água | `--fluent-water` | Aço e a água de cada circuito (k-omega SST), com o caudal do modelo térmico em cada entrada, em vez de h. A água é construída a partir das furações lidas no CAD, por isso os circuitos têm de ser lidos do CAD (sem ficheiros de circuitos). |

4. Os resultados são verificados (soma dos caudais, balanço de energia,
   temperaturas das superfícies, critérios térmicos) e escritos em
   `resultados/<corrida>/`.

## Arranque

```
.venv\Scripts\python icooling.py
```

A janela abre com os valores de `codigo/default_case.toml`. Escolher o ficheiro
do molde (`geometria/<molde>/`), verificar as condições de fronteira, escolher a
análise e carregar em "Submit thermal analysis". Os ficheiros de circuitos são
opcionais: se ficarem vazios, os circuitos são lidos do CAD. Por omissão, a
corrida tem o nome do ficheiro do molde. O registo e os resultados principais
aparecem na janela. "Save case file" guarda os valores num ficheiro de caso e
"Load case file" volta a lê-lo.

O mesmo caso corre sem a janela:

```
.venv\Scripts\python codigo\pyansys\run_thermal.py geometria\<molde>\<caso>.toml --mechanical
.venv\Scripts\python codigo\pyansys\run_thermal.py geometria\<molde>\<caso>.toml --fluent-steel
.venv\Scripts\python codigo\pyansys\run_thermal.py geometria\<molde>\<caso>.toml --fluent-water
```

## Instalação

- Windows com o Ansys 2025 R2 (SpaceClaim, Mechanical, Fluent) em
  `C:/Program Files/ANSYS Inc/v252`. Para outra pasta: "Ansys installation folder"
  na janela, `[ansys] root` no ficheiro de caso ou a variável de ambiente
  `ICOOLING_ANSYS_ROOT`.
- Python 3.12, com dois ambientes na pasta do software:

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r codigo\requirements.txt
py -3.12 -m venv .venv_fluent
.venv_fluent\Scripts\python -m pip install -r codigo\requirements-fluent.txt
```

As análises PyFluent correm as etapas do Fluent com `.venv_fluent` (ou com o
Python indicado em `ICOOLING_FLUENT_PYTHON` ou em `[python] fluent` no ficheiro
de caso). O Fluent arranca com 16 processos e `-mpi=intel`.

## Ficheiros de caso

Um ficheiro de caso (TOML) guarda os ficheiros, as condições de fronteira da
janela e as opções da corrida: `[run] name` (vazio: o nome do ficheiro do molde)
e `[run] timeout_s`, o tempo máximo de cada etapa do SpaceClaim, do Mechanical
ou do Fluent.

## Circuitos de refrigeração a partir do CAD

Sem ficheiros de circuitos, `codigo/geometria/cad_circuits.py` desenha-os a
partir do CAD do molde, numa etapa da corrida com o SpaceClaim sem interface
gráfica:

- paredes dos canais: faces cilíndricas nas cores da água, nas placas cujo nome
  de componente tem 100 (cavidade) ou 200 (macho);
- circuitos: furações ligadas onde os eixos se cruzam, de uma abertura no
  exterior da placa até outra; as furações cegas fora do percurso com mais de
  15 mm são palhetas;
- entrada: nunca é adivinhada. O CAD marca-a: a parede da furação de entrada
  junto à abertura de entrada é pintada com RGB (0, 0, 200). Quando essa furação
  segue a direito até à saída, dividir primeiro a face (por exemplo a 15 mm da
  abertura), para que só a extremidade de entrada fique marcada. Sem marcação,
  ou com as duas extremidades marcadas, a corrida pára e indica as aberturas
  desse circuito.

Os desenhos usados são escritos em `simulacoes/<corrida>/` e
`resultados/<corrida>/`.

**Limitação desta versão.** A leitura dos circuitos a partir do CAD só foi
validada em moldes de teste em que cada abertura é a ponta de uma furação na
face exterior da placa. Num molde real, em que cada
circuito é um sólido próprio e as aberturas estão nas ligações das mangueiras,
fora da placa, as aberturas podem ser mal identificadas e os circuitos saem
errados (troços partidos ou circuitos em falta) sem que a corrida pare. Em
moldes reais, até haver uma versão validada, dê os desenhos dos circuitos
(`.igs`) e confira os circuitos indicados no `run.log` e no `summary.md` antes
de usar os resultados. A análise PyFluent com água precisa dos circuitos lidos
do CAD e tem, por isso, a mesma limitação.

## Um molde novo

Criar `geometria/<molde>/` com o CAD do molde (`.scdoc`, cores Simoldes nas
superfícies moldantes e nas paredes dos canais, entradas marcadas), escolhê-lo
na janela e definir as condições de fronteira; "Save case file" guarda-as num
ficheiro de caso. Em vez da marcação das entradas, podem ser dados desenhos de
circuitos próprios (`.igs`: linhas de centro, um círculo azul em cada entrada e
um círculo preto na ponta de cada palheta).

Para um molde recebido só como ficheiro STEP: colocar o STEP em
`geometria/<molde>/` e preparar o CAD:

```
.venv\Scripts\python codigo\geometria\sc_run.py codigo\geometria\sc_step_to_scdoc.py geometria\<molde>\<molde>.stp geometria\<molde>\step_to_scdoc.json 1800
.venv\Scripts\python codigo\geometria\step_face_colours.py geometria\<molde>\<molde>.stp geometria\<molde>\face_colours.json
set ICOOLING_SC_COLOURS=%CD%\geometria\<molde>\face_colours.json
.venv\Scripts\python codigo\geometria\sc_run.py codigo\geometria\sc_apply_face_colours.py geometria\<molde>\<molde>.scdoc geometria\<molde>\apply_colours.json 1800
```

`codigo/geometria/step_circuits.py` desenha os circuitos directamente a partir
de um STEP com a nomenclatura da ferramentaria (`_Cooling_100_C<n>`,
`_Cooling_200_C<n>`) e as ligações normalizadas; também precisa das entradas
marcadas com RGB (0, 0, 200).
