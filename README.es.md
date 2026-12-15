**Español** · [English](README.md)

![Design Template Autofill](assets/banner.png)

# Design Template Autofill (plantillas que se llenan solas)

Convierte un diseño y una hoja de cálculo en imágenes terminadas, más una copia `.pptx` de cada una que todavía puedes editar.

![base.png sin texto y luego tres tarjetas de evento llenadas desde rows.csv](assets/demo.gif)

## Qué es esto

Exportas tu diseño una sola vez como PNG, sin los textos, y anotas dónde va cada texto. Después le das tus textos, uno por uno o una hoja completa, y te devuelve dos archivos por diseño: el PNG terminado y un `.pptx` donde la imagen es el fondo y cada texto es una caja de texto de verdad. Si algo necesita un ajuste, abres el `.pptx` en Keynote, PowerPoint o Google Slides, o lo arrastras a Canva, y lo corriges a mano.

Funciona con diseños exportados desde Canva (o Figma, Keynote, cualquier app que exporte un PNG). No tiene relación con Canva.

## El problema que resuelve

Cada evento, producto o episodio nuevo pide el mismo gráfico otra vez con otras palabras. Duplicas el diseño, cambias cinco textos, revisas que el título largo no se salga de su caja, exportas y vuelves a empezar. Diez versiones son una tarde. Aquí son un comando, y los títulos largos se achican solos hasta que caben.

## Cómo instalarlo

Necesitas Python 3.9 o más nuevo ([python.org](https://www.python.org/downloads/)). Después, en una terminal:

1. Descárgalo: `git clone https://github.com/valalfuzzi/design-template-autofill && cd design-template-autofill`
2. Instala las dos librerías que usa: `python3 -m pip install -r requirements.txt`
3. Prueba el ejemplo: `python3 autofill.py examples/event-card --rows examples/event-card/rows.csv`

**Sabrás que funcionó cuando** la carpeta `out/` tenga tres tarjetas de evento, cada una en `.png` y en `.pptx`.

## Cómo se usa

**Un diseño.** Pasa cada texto con `--set`:

```bash
python3 autofill.py examples/event-card \
  --set tag="Taller" --set title="Intercambio de plantas y café" \
  --set date="Dom 5 de abril" --set time="9:30 a. m." --set place="Patio de la biblioteca"
```

**Muchos diseños.** Pon un diseño por fila en un CSV (la primera fila son los nombres de los campos) o en una lista JSON, y pásalo con `--rows`. Agrega `--name-from title` para nombrar los archivos según una columna, y `--out otra-carpeta/` para elegir dónde se guardan.

Si un texto no cabe ni en su tamaño más chico, te avisa con el nombre del campo, y los archivos igual se crean para que corrijas ese a mano.

**Editar el .pptx.** Usa las fuentes que nombra tu plantilla. Instálalas antes en tu computadora (la del ejemplo está en `fonts/`, doble clic para instalarla) o súbelas a las fuentes de tu marca en Canva; si no, la app pone otra.

## Haz tu propia plantilla

1. **Exporta tu diseño sin los textos.** Borra u oculta las capas de texto y exporta un PNG. Ese es `base.png`.
2. **Escribe `layout.json` al lado.** Una caja por texto, en píxeles sobre `base.png`. Casi todas las apps de diseño muestran la posición y el tamaño del elemento seleccionado: copia esos números antes de borrar el texto.
3. **Guarda tus archivos de fuente** donde la plantilla los pueda encontrar (`.ttf` u `.otf`).

```json
{
  "name": "Mi tarjeta de evento",
  "size": [1080, 1080],
  "fonts": {
    "bold": {"file": "../../fonts/BricolageGrotesque-Bold.ttf"}
  },
  "boxes": [
    {"field": "title", "x": 80, "y": 190, "w": 660, "h": 330,
     "font": "bold", "size": 104, "min_size": 56, "max_lines": 3,
     "color": "#1D1B33", "align": "left", "valign": "bottom"}
  ]
}
```

| Clave | Qué significa |
|---|---|
| `size` | Ancho y alto de `base.png`. Tienen que coincidir. |
| `fonts` | Un nombre corto para cada archivo de fuente. Las rutas son relativas a `layout.json`. |
| `field` | El nombre del texto: el de `--set` o la columna del CSV. |
| `x`, `y`, `w`, `h` | Dónde empieza la caja y cuánto mide, en píxeles. |
| `size` / `min_size` | El tamaño que quieres y hasta dónde se puede achicar para caber. |
| `max_lines` | Nunca pasar de esta cantidad de líneas (opcional). |
| `color`, `align`, `valign` | `#RRGGBB`; `left`/`center`/`right`; `top`/`middle`/`bottom`. |
| `line_spacing`, `upper` | Alto de línea (1.15 por defecto); `true` para MAYÚSCULAS. |

Las claves que empiezan con `_` se ignoran, así que puedes dejar notas. Un error de tipeo en una clave te da un mensaje claro con el nombre de la caja. `examples/event-card/` es una plantilla completa que puedes copiar.

## Qué hay adentro

- `autofill.py`: toda la herramienta, en un archivo.
- `examples/event-card/`: una plantilla de ejemplo con eventos inventados (`base.png`, `layout.json`, `rows.csv`). `draw_base.py` dibujó el fondo.
- `fonts/`: Bricolage Grotesque, una fuente gratis (SIL Open Font License) que usa el ejemplo.
- `tests/`: pruebas que corren sin internet: `python3 -m unittest discover -s tests`.
- `tools/make_demo.py`: vuelve a armar el GIF de arriba.

## Es seguro porque

Nunca se conecta a internet ni inicia sesión en nada. Lee tu plantilla y tus textos desde tu computadora y escribe los archivos nuevos en la carpeta `out/`. Nada sale de tu máquina.

<details>
<summary>Detalles técnicos</summary>

- **Stack:** Python 3.9+, Pillow (PNG), python-pptx (`.pptx`).
- **Cómo funciona:** cada caja reparte su texto palabra por palabra y baja el tamaño de 1 en 1 px, de `size` a `min_size`, hasta que el texto cabe en el ancho, el alto y `max_lines`. El PNG es `base.png` con las líneas dibujadas encima. El `.pptx` es una diapositiva del tamaño de `base.png` (1 px = 9525 EMU, 96 dpi): el PNG como imagen de fondo completa y una caja de texto por campo, sin márgenes, sin autoajuste y con el tamaño ya calculado (px × 0,75 = pt).
- **Por qué `.pptx`:** las apps de diseño lo importan como cajas de texto reales sobre una imagen. El texto de un PDF suele llegar en líneas sueltas y el de un SVG muchas veces llega como imagen.
- **Limitaciones:** un solo estilo por caja (nada de negritas a mitad de línea). En el `.pptx` los saltos de línea los decide la app, así que una línea puede cortarse en otra palabra. Las fuentes no van incrustadas en el `.pptx`.

</details>

## Preguntas y siguientes pasos

- Lo comparto tal cual: abre un issue y lo miro cuando pueda.
- Licencia MIT. La fuente incluida mantiene su propia licencia (`fonts/OFL.txt`).

## Más herramientas así

Publico herramientas gratis como esta en mi newsletter, [Val en Nerd Heart](https://valatnerdheart.substack.com).

## Quién lo hizo

Lo hice yo, [Valeria Alfuzzi](https://www.valeriaalfuzzi.com), consultora de Notion y arquitecta de sistemas con IA en [Nerd Heart](https://nerdheart.net). Si quieres algo así para tu negocio, o tienes una idea para mejorarlo, escríbeme a [team@nerdheart.net](mailto:team@nerdheart.net) o pasa por [valeriaalfuzzi.com](https://www.valeriaalfuzzi.com).
