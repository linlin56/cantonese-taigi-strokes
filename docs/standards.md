# Standards

This page says which forms and which stroke order we want.

## Which reference

| | Cantonese | Taigi |
| --- | --- | --- |
| Shape | TW-Kai, and Free HK Kai for the parts that differ | TW-Kai |
| Forms | 常用字字形表 (Education Bureau, Hong Kong) | 國字標準字體 (Ministry of Education, Taiwan) |
| Stroke order | 香港小學學習字詞表 (Education Bureau, Hong Kong), see below | 國字標準字體筆順手冊 (Ministry of Education, Taiwan) |
| Number of strokes | Taiwan's | Taiwan's |

Most of these characters are not in the official lists. Then the forms of the list are applied to their parts.

## Hong Kong's stroke order

The Education Bureau of Hong Kong shows the stroke order of 4,762 characters in the [香港小學學習字詞表](https://www.edbchinese.hk/lexlist_ch/). It says that this order is a reference, not the only correct one. We follow it for the Cantonese characters.

Most of our characters are not in that list, so their parts were compared one by one with Taiwan's order. These parts are different:

| Part | In Hong Kong | Characters |
| --- | --- | --- |
| 戈 in 戲, 烕, 戟 | The dot is the last stroke. | 嚱, 搣, 𠽤 |
| Top of 舊 | Horizontal, vertical, then vertical, horizontal. | 嚿 |
| 韋 | The short vertical stroke is first. | 韞 |
| Left of 叚 | The long vertical stroke is first. | 㗇 |
| 匕 in 靴, 背 | The first stroke goes from right to left. | 㗾, 揹 |

The other parts are the same in both, or are not in the list. These ones are not in it: 冇, 泵, 争, 訇, 晒. They follow Taiwan's order, or the order of their own parts.

The list also shows other differences. No Cantonese character needs them today, but a new one could:

- 艹 is horizontal, vertical, horizontal, vertical in 花 and 草. It is horizontal, vertical, vertical, horizontal in 敬, 夢 and 歡.
- 告, 華, 登 and 啟 do not have Taiwan's order.
- The first stroke of 匕 goes from right to left in 化, 北, 老, 此 and 尼, but from left to right in 能 and 旨.

Wikipedia gives another order for 艹 in Hong Kong. We follow the Education Bureau, because it is the source.

## 月 and ⺼

The moon (月) and the meat (⺼) look the same in many fonts.

- 月 has two lines inside.
- ⺼ has a dot, then a rising stroke.

In Taigi, ⺼ is used everywhere in a character, also inside 肖, 育, 背, 胃, 胡, 能, 骨, 龍 and 隨.

In Cantonese, ⺼ is only on the left side. Elsewhere there are two lines, and the first stroke goes straight down in most places.

The code point does not always tell which one it is. 迌, 朒, 前, 甫 and 青 have the moon. 𦜆 and 膶 have the meat.

## Hong Kong's parts

These parts come from Free HK Kai, because their form is not Taiwan's:

| Part | Characters |
| --- | --- |
| 育, 背, 能, 龍 (meat) | 逳, 揹, 𨶙 and 褦, 櫳 |
| 隨 (meat) | 瀡 |
| ⺼ on the left, taken from 肝 | 膶 |
| 麻 | 嫲 |

The other parts were compared with TW-Kai at the same size, and look the same. 巢 (摷), 架 (㗎) and 米 (糉) are a little different: it looks like proportions, not form. A reader should check them.

## Small changes to the font's shapes

A review can find a drawing unbalanced, even when it follows the font. These changes are in `data/adjustments.jsonl`, each one with its reason. They never change the order or the number of strokes.

## 悤

In Taiwan, the two short strokes inside 悤 are separate, as in 總, 聰 and 窗. The Ministry of Education writes them this way, so 摠 does too. In Hong Kong's font they touch.

## Number of strokes

辶 and 艹 have 4 strokes in Taiwan. Both fonts draw 艹 as two separate crosses, so it has 4 strokes in Cantonese too. Make Me a Hanzi has 3 for each.

離 has 19 strokes in Taiwan, so its left part 离 has 11. 麶 follows it and has 22 strokes. Unihan says 21.

育 has 7 strokes in Taiwan and 8 in Hong Kong: in Hong Kong, the dot at the top is a stroke of its own.

Unihan often gives another number, because it counts 3 strokes for 辶 and 艹. Taiwan's number is used first, and Unihan's only when a part has no known number.

## Limits

- The stroke data of Taiwan and of Hong Kong is only used to compare the order. No drawing is copied from it.
- When a part is not in Taiwan's data, its order could not be compared with an official one.
- In 搵 and 韞, we draw 囚 above 皿. The Education Bureau draws 日 there in 媼 and 瘟. A reader from Hong Kong should check which one is right.
- The strokes are cut by a program, then looked at by a person. A mistake can remain.
