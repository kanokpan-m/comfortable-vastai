# 12 Adult gate: provisional pre-fill for the 49 heroes (2026-11-26)

This is a draft for the person who decides, once per hero in the review program, whether a hero may get nude or
partly dressed training pictures. It is not the decision. It leans towards exclusion: "unclear" counts as
"exclude" until the person decides.

**Statuses**

- **adult-candidate**: the game's text says the hero is adult, or gives an adult role and nothing that points to
  youth in the present day, **and** the base look and most skins are drawn adult. "Role-based" marks heroes whose
  lore gives no age at all; their status rests on an adult role plus adult art.
- **exclude**: the lore states or implies a child or teenager in the present-day story, or the art is childlike.
- **unclear**: the present-day age is unknown and the evidence is mixed. Treat as exclude.

A per-hero gate is not enough on its own. 16 of the 28 adult-candidates have at least one flagged skin: 9 have
skins that are drawn younger, wear school uniforms, or are based on characters who are minors in their own
series; 7 more have only milder flags (school theme by name, slightly youthful face). Those skins need a per-skin
block (section 3), and "borrow body from the most revealing skin" must only use allowed skins.

## 1. Result at a glance

| Status | Count | Heroes |
|---|---|---|
| adult-candidate | 28 | Veera, Kahlii, Violet, Butterfly, Mina, Marja, Azzen'Ka, Airi, Ilumia, Lauriel, Natalya*, Taara, Diaochan, Lindis*, Arum*, Celica*, Amily*, Chealotte*, Tel'Annas, Wonder Woman, Omen, Liliana, Veres, Sephera, Dextra*, Yue*, Evita, Goverra |
| unclear (= exclude for now) | 9 | Krixi, Yena, Dolia, Rouie, Roxie, Capheny, Qi, Sinestrea, Dyadia |
| exclude | 12 | Alice, Helen, Astrid, Wisp, Annette, Ishar, Keera, Aoi, Bonnie, Aya, Teeri, Erin |

\* role-based: the lore gives no age; the status rests on an adult role plus adult art.

Hero lore ages that the game states as numbers are all childhood milestones. No hero has a stated present-day
age. Violet (17, then a career) and Sephera ("decades later") are the only ones where the text itself carries
the timeline past 18.

## 2. Per-hero table

Sources: `W<line>` = `E:\AoV\decompiled\game_configs\Languages\TH_Garena_TH\languageMap_WorldConcept.txt`,
`X<line>` = `...\languageMap_Xls.txt` in the same folder. Each entry sits on its own CR-terminated line, so the
line number and the 16-hex entry id both find it. The text is paraphrased in English; a Thai word is given where
the wording matters. Portraits are `E:\AoV\export\splashart\<Hero>\<skin_id>\portrait_bust.jpg`, all of them
viewed (section 5).

| # | Hero (folder, id) | Lore: age evidence (entry id @ line) | Appearance in the official portraits | Skins drawn younger / school / minor characters | Provisional |
|---|---|---|---|---|---|
| 1 | Krixi (Krixi, 106) | Leads the forest army beside the queen and is an idol to the elves; she "grew up" into the role (B45AADB76616A4FC @W2714). Childhood friend of Tel'Annas, who slept a thousand years (0F96C9D665A1D48B @W245); once sent Eland'orr a love letter (75E115995FE27938 @W1823); Aya's singing teacher (8710C9D8D5C79287 @W2085). No age. | Petite fairy. Base 10600 a young woman's face; about half the skins are teen-like. Adult-looking: 10601, 10602, 10606, 10607, 10613, 10621. | 10605 Class Skipper (school uniform), 10609 Springtime Breeze (sailor school uniform), 10611 Terrible Tornado (One-Punch Man's Tatsumaki, drawn childlike), 10617, 10620, 10622, 10603, 10604, 10610, 10618 youthful. No portrait: 10612, 10614, 10698, 10699. | **unclear** (lore leans adult, art youthful) |
| 2 | Veera (Veera, 109) | Half-god who became Queen of Darkness (8AAE0C6FBB6D8EA3 @W2133; 40023DE01AEB5B69 @W970). Maloch, who knew her long before, still sees her as a genius girl (94641CB3060E0007 @W2274); a memory, not her present age. | Adult in base and most skins. | 10917 Ayase Momo (Dandadan heroine, a high-school student), 10916 My Melody's Love, 10912 Elysium (youthful faces); borderline 10910 Love Envoy. | **adult-candidate** |
| 3 | Kahlii (Kahli, 110) | Soul warden and lord of the underworld, formerly a blessing-giver of the Temple of Light (4982D75781EEE263 @W1124). | Adult in all 11. | none | **adult-candidate** |
| 4 | Violet (Violet, 111) | On the streets from 10, youngest military-school entrant, top honours at 17, then served after graduating, rose to commander, later a mercenary (C57501C7CAACF6EF @W2964; X7764). Her school days are past (trivia X85150); she now trains recruits (0D3859BD2FD9910D @W206). | Adult base and most skins. | 11106 First Love and 11121 Thailand Zoo (student-like), 11107 Dimension Breaker (school uniform), 11112 Sprinter (sold in the game's "student skin" set, X86433), 11120 Nobara Kugisaki (16 in Jujutsu Kaisen), 11122 ECHO: Spotlight (youthful). | **adult-candidate** |
| 5 | Butterfly (Butterfly, 116) | Orphan raised by the mercenary guild; became a full mercenary after growing up and passing selection; still takes contracts (13452D52548432DD @W301; 578F4793C4A59955 @W1314). Grew up with Allain; meets him again as a woman (362FFF44BEC19FA7 @W829). Caution: the story of her hiring as Astrid's guard calls her เด็กสาว 'girl', from an old noble's view (F7E72E9196F6E5F8 @W3713). | Adult in base and most skins. | 11610 Lightning Flash Asuna, 11611 Stacia Asuna (Sword Art Online; Asuna is a teenager there, from my own knowledge, not checked here), 11601 Academy (school theme by name, art adult). No portrait: 11615. | **adult-candidate** |
| 6 | Alice (Alice, 118) | Youngest ever servant of the Temple of Light, childlike innocence, called the little princess and a small girl (CB6613ADD9794DA7 @W3052); reading at 5 (B9AB4AA2AFFBD31F @W2783); the adult world is new to her (9E3DE50B4E118129 @W2391). | Child in every skin. | all; 11812 Eternal Sailor Chibi Moon is a child character. No portrait: 11811, 11813. | **exclude** |
| 7 | Mina (Mina, 120) | Cursed from birth, worked from childhood, grew up into a beautiful woman who could have married (E157805429715FF2 @W3375); a woman general in Astrid's war (B36FA757312155C6 @W2693). | Adult in all 13 (12012 Royal Guard: Hawk is androgynous). | none. No portrait: 12009. | **adult-candidate** |
| 8 | Marja (Marja, 121) | Goddess under the God of Light, Edras's chief disciple (631F6F5682C1A815 @W1517); met Volkath in her teens, long ago (AC0D37E7E1DA716C @W2566); once a cheerful young goddess, now a vengeful woman (37772FC502D1B7BD @W849). | Adult in all 9. | none | **adult-candidate** |
| 9 | Azzen'Ka (AzzenKa, 127) | Desert sorcerer who buried the Helios empire (5FDCE31ED7ACE170 @W1452); later fused with the artifact of time in a new body after centuries of strife; the newer text calls Azzen'Ka "she" (2E4C9606ABDF51D6 @W701). | 8 of 9 skins are hooded, masked or non-human; 12708 Occultist is an adult woman. 12707 Spirit reuses the 12700 portrait. | none. Most skins have no human body to show at all. | **adult-candidate** |
| 10 | Airi (Airi, 130) | Leader of the Mist Island ninjas (F358615DEF2B1D47 @W3648); was a child when Tachi protected her, now his partner (B3F203744ED5D47E @W2705); looks after young Aoi (19E55E00E22F51BF @W396). | Adult in all 18. | 13007 Kendo Club (school club theme by name, art adult). | **adult-candidate** |
| 11 | Ilumia (Ilumia, 136) | Founding-era member and ruler of the Temple of Light, calls herself the only god (762BF29CB7BBFA65 @W1828; 6FD113E540C6DC2E @W1716). | Adult in 15 of 16. | 13615 Shuna (collab, drawn teen-like). | **adult-candidate** |
| 12 | Lauriel (Lauriel, 141) | One of the temple's guardian deities, leads the gods' armies (05A9BBD41D0A9179 @W87). | Adult in all 18 shown. | 14114 Senior Prom (prom theme by name; art adult; 14116 Party Queen has a near-identical portrait). No portrait: 14113. | **adult-candidate** |
| 13 | Natalya (Natalya, 142) | Descendant of immortal warriors; the temple courted her with a lavish birthday feast (no age given); she killed her tribe to end its curse and swore loyalty to Veera (668D655D4ED107A5 @W1572). | Adult in all 15. | mild: 14214 Kuromi's Heart (Sanrio collab, gothic-lolita styling), 14204 Shutterbug (blazer and tie). No portrait: 14299. | **adult-candidate** (role-based) |
| 14 | Taara (Taara, 144) | Chieftain and war leader of a mountain tribe; imprisoned, her tribe taxed double for 10 years (6EDABAC96BF021A0 @W1694); led the army that killed Astrid's father and brother (X43812). | Adult in all 11 (14402 and 14403 share one portrait). | none | **adult-candidate** |
| 15 | Diaochan (Diaochan, 152) | Legendary beauty of the Dragon Kingdom who accepted only general Dong Zhuo (5782043BE4B42335 @W1311); love at first sight with Lu Bu (X87892). | Adult in base and most skins. | 15212 Eternal Sailor Moon (a schoolgirl in her series); mild: 15204 WaVe: Diamond (youthful idol), 15205 Prom Queen (prom theme, art adult). | **adult-candidate** |
| 16 | Yena (Yena, 154) | Sister born when Yena was 5, joined the revolution at 10, met Murad at 15 (86AF22D10D17D554 @W2077; X48667); Murad is her age (934E2EF307DBE1E4 @W2252); the present is "a few years" later (1A60F8EDB91CA0DF @W411); the mage Dirak calls Murad and Yena "those two kids" (เด็ก) (AFD3F354A35E611C @W2628). No present-day age. | Adult in all 15. | none drawn younger. "Cheerleader Yena" (not in the export) is in the game's student-skin set (X86433). | **unclear** (probably late teens to early twenties; not stated) |
| 17 | Dolia (Dolia, 159) | Mermaid who takes the form of a young woman (หญิงสาว) and knows little of the world; no age (C327FE0E7742AE25 @W2933). | Big-eyed, youthful faces. | 15901 Golden Tide, 15903 Unfolding Reverie look teen-like. | **unclear** |
| 18 | Lindis (Lindis, 177) | The moon tribe picks one young woman (หญิงสาว) every 30 years as priestess; Lindis is Luna's younger sister; no age (E5AC5D583BA41324 @W3448). | Adult in all 9. | none | **adult-candidate** (role-based; age not stated) |
| 19 | Helen (Helen, 184) | Born from the World Tree, raised by Payna as a mother would (A3EE51B21FD365A2 @W2476); stories call her "little Helen", carried on Payna's back (BF8EC58DD41F1D8B @W2871). July 2022 patch notes: Helen replaced Payna as the hero, an elf raised by Payna ([patchnotology](https://sites.google.com/view/patchnotology/arena-of-valor/official-patch/patch-notes-july-2022)). | 18400 Original shows an adult antlered woman and 18402 Athanorian Nights an adult woman; 18403 to 18409 youthful to childlike (18408 Blossomy Belle chibi, 18407 Bed-time Story). | 18400 and 18402 look like Payna-era art (see section 4); all Helen skins excluded. | **exclude** |
| 20 | Arum (Arum, 187) | Came to Tamuq ten years ago with her father, a guard who became a general; commands spirit beasts (C1B0C1160407888A @W2906); saved the lion Leo as a child (94D7C34ED43B0EC6 @W2280); studies war manuals and steadies the defenders (EC0024B04BC4AC7F @W3529). No age. | Adult in all 13. | mild: 18709 Love Envoy. "Northern Guardian Arum" (not in the export) is in the student-skin set (X86433). | **adult-candidate** (role-based) |
| 21 | Rouie (Rouie, 191) | Born from primal energy as a bewildered little girl (เด็กหญิง); Ilumia made her the youngest priest; Tulen says the temple is not a nursery; later called a young woman (หญิงสาว) (7231D420F288A692 @W1761). | Young woman in the base look. | 19104 Beast Gang: Parrot, 19109 Reunion of Time, 19110 Sugar High, 19111 Vow of Eternal Love look teen-like. | **unclear** |
| 22 | Celica (Celica, 192) | New leader of the Night Owls gang; once Moren's apprentice, ran off with a boyfriend; Wisp's elder sister (875B93016C12AC2F @W2087); was used by a man (X131063). No age. | Adult in all 8. | none | **adult-candidate** (role-based) |
| 23 | Amily (Amily, 193) | Orphan trained by Shadow Hands, passed the final test and escaped; ten years since she promised her parents to find her sister (A174376D9E2AD3FB @W2435; 57B9F221FC51174C @W1319). No age. | Adult in most. | 19312 High School Detective (school theme), 19310 Dreamland Guardian (youthful). | **adult-candidate** (role-based) |
| 24 | Chealotte (Chealotte, 206) | Thai name "Charlotte"; no lore in WorldConcept (0 hits). Honor of Kings lore as mirrored by HoKStats (a fan site citing the official HoK world site): an elegant knight of noble heritage from Sunset, travelling to defend her family's honour; no age ([hokstats](https://hokstats.pages.dev/heroes/charlotte/)). | 20600 Classic an adult knight; 20601 Hexsword anime-styled young adult. | mild: 20601 Hexsword. | **adult-candidate** (role-based; thin) |
| 25 | Tel'Annas (TelAnnas, 501) | Fairy Queen who slept a thousand years after killing the Lord of Darkness, her face unchanged (7AE38192320B5AA7 @W1896); Volkath remembers her as a young queen newly on the throne (B213672DAAFD6FFE @W2665); school days long past (X15048). | Adult in base and most skins. | 50108 Dimension Breaker (school uniform); mild: 50102 Navy Cadet, 50118 Legendary Sorceress (sailor-style uniforms). No portrait: 50109, 50199. | **adult-candidate** |
| 26 | Astrid (Astrid, 502) | Not yet 18 when she swore lifelong fealty to Thane; the same war story calls her เด็กสาว 'girl' (B36FA757312155C6 @W2693); a young girl (สาวน้อย) taking up her family's honour after her father and brother died (578F4793C4A59955 @W1314); "more grown-up" after a later voyage (5A1418957335B7A9 @W1356); engaged to Thane (X88396). No present-day age. | Adult in all 12. | (whole hero excluded) | **exclude** (lore places her story under 18; adult art alone cannot override it) |
| 27 | Wonder Woman (Wonder_Woman, 504) | Princess Diana of the Amazons, who has protected people for years (B4DB9DD6A629A680 @W2721). | Adult in both. | none | **adult-candidate** |
| 28 | Omen (Omen, 506) | Demon-born reaper, one of the Abyss's four generals (4C053639515B1804 @W1157). | Adult man. | none | **adult-candidate** |
| 29 | Wisp (Wisp, 508) | Moren's adopted daughter and Max's little sister, refers to herself with the child's pronoun หนู (DF6E8060DF7FA25A @W3342); trivia calls her a little kid rapper (X90319). | Child in all 11. | all. No portrait: 50804. | **exclude** |
| 30 | Liliana (Liliana, 510) | Made by the gods at the world's beginning; the oldest being in Athanor (F82299F1DDCFF4B5 @W3717; 0B9092ED92D5EFDF @W180). | Base adult; several skins youthful. | 51008 Springtime Breeze (sailor school uniform), 51002 Idol, 51004 Natsu Matsuri, 51009 WaVe: Oscillator, 51015 Coven Grocery, 51006 Racer. | **adult-candidate** (with those skins blocked) |
| 31 | Roxie (Roxie, 514) | Raised by family friends of an adventurer clan, dreams of adventuring with her prince charming (1CE62A51715A1AD3 @W452); helped by Moren since childhood (CDDEBAB66240E5B4 @W3084). No age. | Teen-like faces in all 9. | all youthful (51403 Maid Cafe, 51405 Gingy Skater). | **unclear** |
| 32 | Annette (Annette, 519) | Trainee mage from the magic school (35B6C2B25AECCC35 @W818); the mayor calls her เด็กสาว 'girl' and the narrator calls her สาวน้อยนักเวท 'young girl mage' (298EAED795D87A4D @W638); no age given; still returns to the academy to study (X61439); admires Sephera from the school library (0386BF1DB7F9C4DC @W55). | Youthful in all 13. | 51907 Karakura First High School (Bleach school uniform). | **exclude** |
| 33 | Veres (Veres, 520) | Orphanage until 13, then Quillen's testing ground (148840A2C48D3EA6 @W322; A5E3DFFAF43A4798 @W2502); still a เด็กสาว 'girl' at her blood ritual (71F5A95D55027ED8 @W1753); later Quillen's new secretary (944D811983D08B89 @W2268) and the disciple he raised from childhood to adulthood (E0359247DCA8E781 @W3358). | Adult in nearly all 17. | mild: 52015 Cheerleader Captain. | **adult-candidate** |
| 34 | Capheny (Capheny, 524) | Back from studies in Mildar six months ago; after escaping Veres she is "still too young" (ยังเด็ก) to understand politics (32C05D26EB54D142 @W778); a later story speaks of "the Videl family's girl" (เด็กหญิง) next to Capheny (4237744F3C019885 @W1009). | Young woman in the base look; many skins youthful. | 52401 Maid Cafe, 52402 Idol, 52412 Joyous Rendezvous, 52415 Bugcats Assembly. | **unclear** |
| 35 | Ishar (Ishar, 526) | Ages 10, 11 and 15 (kidnapped), then leaves for the magic school (61AAC848FA169CFE @W1484); another story calls her a 13-year-old girl (เด็กหญิงวัย 13) kidnapped on the way to school (944D811983D08B89); a high-school student (X91430); "little Ishar" when Veres visits (944D811983D08B89 @W2268). | Young or teen in 52600 to 52609. | all. The portraits of 52610 to 52612 are Sephera's (section 4). | **exclude** |
| 36 | Sephera (Sephera, 527) | Youngest Lorenzo family mage at 13 (3D6D59273B5108CD @W931); the Letor story starts 13 years ago with both not yet of age and ends decades later with her a leading mage (4820A840B33F67CE @W1110); has students of her own (CB802639F3FFD74E @W3055). | Adult in all 13. | mild: 52703 Idol. | **adult-candidate** |
| 37 | Qi (Qi, 528) | Trained in the family fist art from childhood for over ten years; set out after her father's death (05EBA7279E02D366 @W95); now head of the dojo (6F328DC83E50FD91 @W1702); her father once planned a tournament to find her a husband (8B02E237FBFF3A32 @W2138); when Lu Bu lifts her by the collar she calls it an adult bullying a child (0BD67AA8D70A56B0 @W185). | Base a young adult. | 52809 Milim Nava (Tensura; drawn as a little girl), 52810 Annie Leonhart (Attack on Titan; a teenager there, own knowledge), 52803 Flash Fist, 52804 Master Qilin youthful. | **unclear** |
| 38 | Keera (Keera, 531) | Half-elf girl (เด็กหญิง) taken in by Sephera, who calls her "little one"; now an ordinary student at Carano (A2FAADB36ABD3A6E @W2460; A28E2155A6802F0D @W2452; 753870B26495563D @W1816). | Teen-like in most. | 53102 Carano Scholar and 53104 Springtime Breeze (school uniforms), 53107 Nezuko Kamado (Demon Slayer, about 12 to 14). | **exclude** |
| 39 | Dextra (Dextra, 534) | Half-elf orphan living alone at the forest edge; took in young Sinestrea and watched her grow up; her protector (BD9206D60CCDFD42 @W2835). No age. | Adult in all 9. | none | **adult-candidate** (role-based) |
| 40 | Sinestrea (Sinestrea, 535) | Family massacred when she was 12 (719801C6FCD52C4E @W1742); young and weak when Dextra found her, the assassins found them a few years later (BD9206D60CCDFD42 @W2835); Dextra keeps her childhood photo (0447C26236A2AB47 @W66). No present-day age. | Adult-looking in most of 12. | none clearly younger. | **unclear** |
| 41 | Aoi (Aoi, 536) | Described as a mixed-blood เด็กสาว 'girl'; mother kidnapped when she was 7 (9D316E403AD7028C @W2373); Airi looks after her (19E55E00E22F51BF @W396). | Teen-like faces. | all; 53612 Mikasa Ackermann (Attack on Titan; a teenager there, own knowledge). No portrait: 53603. | **exclude** |
| 42 | Bonnie (Bonnie, 541) | Grew up in an orphanage, queen of the kids there, led their escape, began mercenary training (A305C897615A7EC8 @W2461; D145C098BE1CBE34 @W3138). | Child or teen in all 6. | all | **exclude** |
| 43 | Aya (Aya, 543) | A little squirrel born of the World Tree spirit; a little idol who naps on Eland'orr's shoulder and calls Krixi big sister (4B8EFF826D238757 @W1151; 05C2A78F8B5780AB @W92). | Childlike in all 8. | all; 54304 Springtime Breeze (school uniform). | **exclude** |
| 44 | Yue (Yue, 545) | Tenth princess of the Dragon Realm, schemes for the throne (808185FB524ADCB7 @W1976); has her own soldiers and remembers childhood with the soul warden (227A0FDDE7DA234B @W535); mother long dead (AE01E79519CEBAD9 @W2599). No age. | Adult in 7 of 8. | 54508 ECHO: Breakthrough (youthful idol). | **adult-candidate** (role-based) |
| 45 | Teeri (Teeri, 546) | Youngest child of a poor family, sold to priests, taken to the temple by Lauriel (CB06507810456C6F @W3049); refers to herself as หนู and is called "little girl" (6F2AB33B68F0E443 @W1701); a trainee priest and "little rascal" (0DD6E8016BD134D9 @W216). | Childlike or teen in all 8. | all | **exclude** |
| 46 | Erin (Erin, 567) | Thai text: a dancer on the road with a young woman; no age (0B3C2A68593FAB3E @W173). Honor of Kings lore via HoKStats: a young elf princess who left just before her coming-of-age ceremony ([hokstats](https://hokstats.pages.dev/heroes/erin/)); Charlotte's relationship line there calls her a little elf ([hokstats](https://hokstats.pages.dev/heroes/charlotte/)). | Young-adult elf in 56700, 56701, 56705. | 56703 Miraculous Journey, 56704 Hypnotic Beyond youthful. | **exclude** (the only age statement says not yet of age; source is a fan mirror) |
| 47 | Dyadia (Dyadia, 577) | A matchmaking young woman (สาว) lost in the forest with two servants, who expects to meet her own soulmate (286EFCE02481AFE1 @W619); life in Afata reminds her of her childhood (42D0B06DA58F255C @W1016). HoKStats: a Ferali "Mystic", called a young mystic ([hokstats](https://hokstats.pages.dev/heroes/dyadia/)). | One portrait, adult-looking. | none | **unclear** (one portrait, no age) |
| 48 | Evita (Evita, 589) | The last Darkfolk made by the God of Darkness; planned her mission for a thousand years (C5E25FCA86C0DF4B @W2973; 42E3DA7E286AA750 @W1018). | One portrait, adult with a youthful face. | none | **adult-candidate** |
| 49 | Goverra (Goverra, 596) | Eldest Videl daughter, joined the Federation guard, now "Mecha Commander" who pays Bonnie for jobs (80EF65CD5ED8670A @W1985; B63E8A2C1DEEFADF @W2745). | Adult in all 3. | none | **adult-candidate** |

## 3. Skins to block even for adult-candidate heroes

Strong (school uniform, childlike, or a character who is a minor in her own series):

| Hero | Skins |
|---|---|
| Veera | 10917 Ayase Momo, 10916 My Melody's Love, 10912 Elysium |
| Violet | 11106 First Love, 11107 Dimension Breaker, 11112 Sprinter, 11120 Nobara Kugisaki, 11121 Thailand Zoo, 11122 ECHO: Spotlight |
| Butterfly | 11610 Lightning Flash Asuna, 11611 Stacia Asuna |
| Ilumia | 13615 Shuna |
| Diaochan | 15212 Eternal Sailor Moon |
| Amily | 19312 High School Detective, 19310 Dreamland Guardian |
| Tel'Annas | 50108 Dimension Breaker |
| Liliana | 51008 Springtime Breeze, 51002 Idol, 51004 Natsu Matsuri, 51009 WaVe: Oscillator, 51015 Coven Grocery, 51006 Racer |
| Yue | 54508 ECHO: Breakthrough |

Mild (theme by name, or slightly youthful; art otherwise adult): Veera 10910; Butterfly 11601 Academy; Airi
13007 Kendo Club; Lauriel 14114 Senior Prom (and 14116, near-identical portrait); Natalya 14204, 14214; Diaochan 15204,
15205 Prom Queen; Arum 18709; Chealotte 20601; Tel'Annas 50102, 50118; Veres 52015 Cheerleader Captain;
Sephera 52703 Idol. Being protective, I would block these too for nude and partly dressed pictures. Partly
dressed pictures that keep part of a school uniform are exactly what the gate is meant to prevent.

The same block applies to body donors: rig-roster's "borrow body from the most revealing skin" must pick only
from skins allowed here.

## 4. Data problems found on the way

- **Ishar's last portraits are Sephera's.** `splashart\Ishar\52610`, `52611` and `52612` (Capoo Scoot, Freak
  Show, Card Duelist; all listed in stage.json) are byte-identical (MD5) to `Sephera\52700`, `52701`, `52702`;
  the unlisted `Ishar\52613` and `52614` equal `Sephera\52703` and `52704`. Anyone reviewing Ishar by portrait
  would see an adult woman who is not Ishar. Status unaffected (Ishar is excluded).
- **Helen mixes two characters.** Helen replaced Payna in July 2022 (patch notes above). The 18400 Original
  portrait is an antlered adult woman, matching Payna's horns in the lore (BF8EC58DD41F1D8B @W2871), and 18402 is
  an adult woman; the other seven Helen skins are youthful or childlike. Check which 3D model the export holds for
  18400 and 18402. If one is Payna, that is a separate (adult) identity and a separate decision.
- **14 stage.json skins have no portrait:** Krixi 10612, 10614, 10698, 10699; Butterfly 11615; Alice 11811,
  11813; Mina 12009; Lauriel 14113; Natalya 14299; Tel'Annas 50109, 50199; Wisp 50804; Aoi 53603. So 566 of the
  580 skins were judged by portrait.
- **8 portrait folders are not in stage.json:** Veera 10919, Lauriel 14112 (same file as Dolia 15902), Helen
  18401, Ishar 52613 and 52614, Dextra 53403, Aoi 53613, Dyadia 57708 (same file as Veera 10916). I did not open
  them.
- Shared portraits inside a hero, probably variant skins: Butterfly 11604 = 11633 to 11638 (Technoblade),
  Azzen'Ka 12700 = 12707, Taara 14402 = 14403.

## 5. Method (to reproduce)

1. **Thai text.** Split both files on the regex `([0-9A-F]{16})_## = `: 3830 entries in WorldConcept, 151086 in
   Xls. Each entry also ends with a bare CR (3831 and 151087 CR-separated lines), which is why the files look
   run together in viewers that ignore CR. Python 3.14, read-only.
2. **Where the lore is.** WorldConcept holds the biographies and stories (48 of 49 heroes have entries;
   Chealotte has none). Xls holds one-line trivia entries starting with เกร็ดความรู้ 'trivia', plus skill and
   shop text; a search for biography sentences in Xls found nothing.
3. **Age words searched** (contexts within about 220 characters of the hero's name): อายุ 'age', ขวบ 'years old
   (children)', digit + ปี 'N years', เด็ก 'child', เด็กสาว / เด็กหญิง 'girl', สาวน้อย 'little girl', หนูน้อย,
   ตัวน้อย 'little', หนู (child's self-reference), วัยรุ่น 'teenager', ผู้ใหญ่ 'adult', หญิงสาว 'young woman', เยาว์
   'youth', นักเรียน 'student', มัธยม / ม.ปลาย 'high school', บรรลุนิติภาวะ 'come of age'. ปี on its own is useless:
   it also matches ปีศาจ 'demon' and ปีก 'wing'. Then I read each hero's main biography in full (about 45,000
   Thai characters) and the story passages the keyword hits pointed to.
4. **Portraits.** One contact sheet per hero (200 px tiles, labelled with skin id and name from stage.json), built
   only from `portrait_bust.jpg`; every available portrait (566) was looked at. MD5 comparison found the duplicates
   in section 4. Nothing else under `E:\AoV\export` was opened except stage.json.
5. **Web**, only for gaps: HoKStats (fan site that mirrors the official Honor of Kings world-site lore) for
   Charlotte, Erin and Dyadia; Patchnotology (fan-run patch notes) for Helen; MyAnimeList and Beebom/Sportskeeda
   for two collab characters' ages; Dexerto/AttackOfTheFanboy for Nezuko.
6. Working files (parsed text, keyword dumps, contact sheets) are only in this session's scratchpad,
   `C:\Users\KNP\AppData\Local\Temp\claude\2e47962f06ad31c4\1d970968-1faa-4ab6-9952-f51e16f13028\scratchpad\agegate\`,
   not in the project.

## 6. Claims checked

| Claim | Verdict | Evidence |
|---|---|---|
| The Thai game text holds hero lore with age statements | partly | Biographies exist for 48 heroes (WorldConcept). Numeric ages are all childhood milestones (Violet 10/17 @W2964, Veres 13 @W322, Ishar 10/11/15 @W1484 and 13 in 944D811983D08B89, Yena 5/10/15 @W2077, Sephera 13 @W931, Sinestrea 12 @W1742, Aoi 7 @W2373, Alice 5 @W2783, Astrid under 18 @W2693). No present-day ages. |
| Entries are `<16 hex>_## = <text>` run together without newlines | partly | The pattern split works (3830 / 151086 entries), but each entry ends in a bare CR, so line numbers can be cited. |
| languageMap_Xls.txt holds hero lore | partly | Only one-line trivia (e.g. X91430, X90319, X85150) and shop/skill text; no biographies. |
| Splash-art folders match stage.json, one portrait per skin | partly | All 49 names match; 566 of 580 skins have a portrait; 8 extra folders; Ishar 52610 to 52612 show Sephera. |
| One decision per hero is enough for the nude/partly dressed gate | refuted | 9 of 28 adult-candidates have skins drawn younger, in school uniforms, or based on minors from other series, and 7 more have milder flags (section 3). |
| English AoV/HoK wikis can confirm or fill gaps | partly | Fandom AoV wiki answered HTTP 402, Liquipedia and TV Tropes 403; only fan mirrors (HoKStats, Patchnotology) were readable. |

## 7. Not verified

- The official Honor of Kings world-site pages for Charlotte, Erin and Dyadia: only the HoKStats mirror was
  readable. Erin's "before her coming-of-age ceremony" rests on it.
- Which 3D model the export holds for Helen 18400 and 18402 (portraits only, by instruction).
- Canonical ages of Asuna (Sword Art Online), Annie Leonhart and Mikasa Ackermann (Attack on Titan) and Shuna and
  Milim (Tensura): stated from my own knowledge, not checked. The skin blocks rest on the portraits anyway.
- Whether any newer Thai text (lanMapIncremental.txt, languageMap.txt) adds ages; I searched only WorldConcept
  and Xls fully. languageMap.txt uses a different line format (lowercase ids).
- Ages in other regional texts (Chinese HoK originals). Not looked at.

## 8. Open questions for the person

1. Accept role-based adult status where the lore gives no age at all (Natalya, Lindis, Arum, Celica, Amily,
   Chealotte, Dextra, Yue)? Yue matters most, since earlier Yue rounds exist.
2. Block the "mild" theme skins (Kendo Club, Senior Prom, Academy, Cheerleader Captain, Prom Queen) as well, or
   only the strong list?
3. Helen: is 18400/18402 Payna in the export? If so, does Payna get her own adult identity?
4. The nine unclear heroes (Krixi, Yena, Dolia, Rouie, Roxie, Capheny, Qi, Sinestrea, Dyadia): keep excluded, or
   allow only after a closer look? Krixi, Qi and Capheny also have clearly childlike or school skins.
5. Astrid: excluded because her own story puts her under 18; keep excluded unless an official present-day adult
   age turns up.

## 9. Evidence in plain words, re-checked 2026-12-03

For a reader who does not know the lore. The entries cited here were read again in the game's Thai text, and Erin's
line on HoKStats. "Art" repeats the portrait review in section 2; this time only one portrait per blocked hero was
looked at. No hero has a stated present-day age, so "strong" means the text and the art agree, not that a number exists.

### Excluded (12)

| Hero | Who she is | Evidence | Art | Strength |
|---|---|---|---|---|
| Alice | Youngest servant the Temple of Light ever had | Temple staff dote on her like a daughter; "child's innocence"; เจ้าหญิงน้อย 'little princess'; เด็กสาวร่างเล็ก 'small girl' (CB6613ADD9794DA7) | Child in every skin | strong |
| Wisp | Inventor Moren's adopted daughter, Max's little sister | Calls herself หนู, a child's "I" (DF6E8060DF7FA25A); หนูน้อยแรปเปอร์ 'little kid rapper' (X90319) | Child in all 11 | strong |
| Ishar | Official's daughter with a pet monster, Furball | เด็กหญิงวัย 13 'a girl of 13', taken on her way to school (944D811983D08B89); 10, 11 and 15 in her biography (61AAC848FA169CFE); has a high school (X91430) | Young or teen | strong |
| Aya | Squirrel spirit who became a singer | ไอดอลตัวน้อย 'little idol' (4B8EFF826D238757); calls herself หนู and Krixi "big sister" (05C2A78F8B5780AB) | Childlike in all 8 | strong |
| Keera | Half-elf orphan rescued by Sephera | เด็กหญิง 'little girl' when rescued, now an ordinary student at Carano (A2FAADB36ABD3A6E); Sephera calls her หนูน้อย 'little one' (A28E2155A6802F0D) and "this child" (753870B26495563D) | Teen-like in most | strong |
| Teeri | Adopted girl recruited to the temple by Lauriel | Calls herself หนู and is called สาวน้อย 'young girl' (6F2AB33B68F0E443); เจ้าตัวแสบ 'little rascal', trainee priest (0DD6E8016BD134D9). Against: she grew up normally and has a temple job (CB06507810456C6F) | Childlike or teen in all 8 | fairly strong |
| Bonnie | Orphan who builds machines from scrap | "Queen of the children" in the orphanage; leads the children's escape from forced labour (A305C897615A7EC8). No age | Child or teen in all 6 | fairly strong |
| Helen | Born of the World Tree, raised by Payna | "Little Helen" rides on Payna's back and says หนู (BF8EC58DD41F1D8B); Payna is her guardian (A3EE51B21FD365A2). Against: the "little" scene is in the past | Youthful to childlike, except 18400 and 18402 (probably Payna) | fairly strong |
| Annette | Trainee wind mage posted to Seasoul | สาวน้อยนักเวท from the narrator and เด็กสาว 'girl' from the mayor; the school can recall her (298EAED795D87A4D); still goes back to study (X61439). No age | Youthful in all 13, not childlike in the base portrait | medium |
| Aoi | Ninja whose mother was abducted | เด็กสาว 'girl'; 7 at the abduction, has trained since (9D316E403AD7028C); Airi looks after her (19E55E00E22F51BF). No present age | Teen-like | medium |
| Astrid | Heir of House Rose, knight of Thane | Not yet 18 when she swore loyalty to Thane; he sees a เด็กสาว 'girl' (B36FA757312155C6). Against: later "more grown-up" (5A1418957335B7A9) | Adult in all 12 | weaker: one past age |
| Erin | Runaway elf princess | Fled just before her coming-of-age ceremony (Honor of Kings lore, HoKStats mirror). Nothing about age in the Thai text (0B3C2A68593FAB3E) | Adult-looking base, two youthful skins | weaker: one mirrored line |

### Unclear (9)

These are not findings that the hero is a minor. They are heroes the text does not settle.

| Hero | Points to young | Points to adult |
|---|---|---|
| Dyadia | Nothing found | "Young woman" looking for a soulmate; childhood is a memory; adult-looking portrait |
| Krixi | About half the skins look teen-like; school uniforms; one childlike skin | Army leader at the queen's side who "grew up" (B45AADB76616A4FC) |
| Qi | Says "an adult bullying a child" when Lu Bu lifts her, probably a figure of speech (0BD67AA8D70A56B0); 52809 is drawn as a little girl | Trained for about ten years, ran and closed the dojo (05EBA7279E02D366); father wanted to find her a husband (8B02E237FBFF3A32) |
| Dolia | Big-eyed, youthful faces | Takes the form of a หญิงสาว 'young woman' and lives alone (C327FE0E7742AE25) |
| Rouie | Wakes as a เด็กหญิง 'little girl'; youngest priest | Same entry later calls her หญิงสาว 'young woman' (7231D420F288A692) |
| Yena | 15 when she first sees Murad, then only "a few years" pass (1A60F8EDB91CA0DF); called one of "two children" (AFD3F354A35E611C) | Adult in all 15 skins |
| Sinestrea | 12 when her family is killed (719801C6FCD52C4E), then "only a few years" on the run (BD9206D60CCDFD42) | Adult-looking in most skins |
| Capheny | "Still too young" to understand politics (32C05D26EB54D142); probably the "Videl family's girl" (4237744F3C019885) | Finished her studies and works on a weapons project |
| Roxie | Raised by family friends, only now setting out (1CE62A51715A1AD3); teen-like faces in all 9 | Nothing found |

## Sources

Local (read-only):
- `E:\AoV\decompiled\game_configs\Languages\TH_Garena_TH\languageMap_WorldConcept.txt` (lines given as W<n>)
- `E:\AoV\decompiled\game_configs\Languages\TH_Garena_TH\languageMap_Xls.txt` (lines given as X<n>):
  X7764, X15048, X43812, X48667, X61439, X85150, X86433, X87892, X88396, X90319, X91430, X131063
- `E:\AoV\export\stage.json` (hero folders, ids, skin names)
- `E:\AoV\export\splashart\<Hero>\<skin_id>\portrait_bust.jpg` (566 portraits)

Web (fetched 2026-11-26):
- Patchnotology, AoV patch notes July 2022 (Payna to Helen revamp): https://sites.google.com/view/patchnotology/arena-of-valor/official-patch/patch-notes-july-2022
- HoKStats Charlotte: https://hokstats.pages.dev/heroes/charlotte/
- HoKStats Erin: https://hokstats.pages.dev/heroes/erin/
- HoKStats Dyadia: https://hokstats.pages.dev/heroes/dyadia/
- Nobara Kugisaki, age 16: https://myanimelist.net/character/164472
- Momo Ayase, high-school student: https://beebom.com/dandadan-character-ages and https://sportskeeda.com/anime/how-old-momo-dandadan-age-explored
- Nezuko Kamado, 14 with a body that stays about 12 (as summarised by web search; pages not opened): https://www.dexerto.com/anime/how-old-is-nezuko-in-demon-slayer-2641157/ and https://attackofthefanboy.com/anime/how-old-is-nezuko-in-demon-slayer-nezuko-age-in-all-seasons/
- The MyAnimeList and Beebom/Sportskeeda ages above also come from search-result summaries; I did not open those pages.
- Not reachable: https://arenaofvalor.fandom.com/wiki/Yena (402), https://liquipedia.net/arenaofvalor/Yena (403),
  https://tvtropes.org/pmwiki/pmwiki.php/Characters/ArenaOfValorArcherHeroes (403)
