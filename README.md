# cantonese-taigi-strokes

Stroke order data for the Cantonese and Taigi characters that are missing from [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) and [animCJK](https://github.com/parsimonhi/animCJK).

It works with [Hanzi Writer](https://hanziwriter.org/), and with any tool that reads the same format.

## Status

Every character has been reviewed by me (the owner of the repo). However, I'm not a native speaker, just a person passionated by Sinitic languages. If you see a mistake, please make an issue.
I tried my best to respect stroke orders (Taiwan and Hong Kong), but mistakes can happen!

| | Cantonese | Taigi |
| --- | --- | --- |
| Missing characters | 113 | 419 |
| File | `graphicsYue.jsonl` | `graphicsNan.jsonl` |

Each [release](https://github.com/linlin56/cantonese-taigi-strokes/releases/latest) has both files. Some characters are in both files, and their drawings can be different.

These files complete another one. For the usual characters, you also need Make Me a Hanzi or animCJK.

## Format

There is one character on each line, as in Make Me a Hanzi:

```json
{"character": "佢", "strokes": ["M ... Z"], "medians": [[[272, 743], [160, 500]]]}
```

The first line of the file is a notice, without a character. Skip it if your tool does not.

## Help with the review

Do you read Cantonese or Taigi? Your help is very welcome!

If a character is wrong, make an issue with the character and what should change. The forms and the stroke order we want are in [docs/standards.md](docs/standards.md).

## Build it yourself

You do not need this to use the strokes: they are in [data](data), and in the releases.

To build the project, you need [uv](https://docs.astral.sh/uv/).

```sh
uv run python -m strokes_builder fetch
uv run python -m strokes_builder build
```

- `fetch` downloads the fonts and the other stroke data, about 170 MB.
- `build` makes the strokes from the recipes, in `data/recipes.jsonl`. It takes a few minutes.

## Licences

- The code is under the [GNU General Public License](LICENSE), version 3 or later. Copyright (C) 2026 linlin56.
- The strokes are under the [Arphic Public License](ARPHICPL.TXT).
- The sources and their licences are in [NOTICE.md](NOTICE.md).
