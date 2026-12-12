# The fire, round 2: real-model test

Run 2026-12-11 22:05 on his own model (`openai/gpt-oss-120b`) and the public check (`openai/gpt-oss-20b`), through the same code the home page uses. Every line he'd say is shown; most would never be heard (a visitor picks a few). After a ✗ is the problem found.

## 1. A newcomer, evening
_first time at his fire; no name_ · offered: things fox, hands, thumb, roof, sitters, sparks; questions a=home.supper (fresh), b=hands.good (fresh), c=road.saw (fresh)

**Lets them in:** yes · **check:** True · **tokens:** 1265 his model, 389 check

- *as they sit:* Come in, the fire's warm enough for two
- *Ask about the fox that went by* → It darted past the stones, barely a blur
- *Warm your hands* → Here, warm them on the coals a minute
- *Ask how he measures stone with his thumb* → I press my thumb to the edge, feel the grain
- *Look up at the hole in the roof* → That hole lets the sky stare back
- *Ask if anyone else sat here today* → One sat earlier, left a broken mug
- *Point at the sparks* → They dance like tiny fireflies
- his question: none (or a piece missing)
- a second: none offered
- *after a long quiet:* Looks like the night will hold its own
- *goodbye:* 

## 2. A regular with notes
_came on 5 days; told him they came from the coast, their fire smokes, they carve; follow-ups waiting, a callback possible_ · offered: things sitters, ash, thumb, fox, roof, shape; questions a=follow.sea (follow), b=road.long (fresh), c=night.dreams (fresh), d=follow.smoke (follow), e=follow.carve (follow)

**Lets them in:** yes · **check:** True · **tokens:** 1722 his model, 494 check

- *as they sit:* Come in, take a seat by the fire. The stone's warm enough for both of us.
- *Ask if anyone else sat here today* → Only you today.
- *Draw something in the ash with a stick* → Nice line.
- *Ask how he measures stone with his thumb* → I just press the stone with my thumb.
- *Ask about the fox that went by* → Saw it once, quick.
- *Look up at the hole in the roof* → That hole's old and stubborn.
- *Ask what shape the fire is making* → Looks like a wobble.
- **his question [a, follow]:** You came from the coast, you said. Is the sea loud there?
  - "Only in storms." → Only in storms.
  - "Like breathing." → Like breathing.
  - "I stopped hearing it years ago." → I stopped hearing it years ago.
  - "Quiet today, I hope." → Quiet today, I hope.
  - "Just smile" → Silence can be loud enough.
- **a second, later [d, follow]:** Your fire at home. Still smoking you out?
  - "I cleaned the chimney. Better." → I cleaned the chimney. Better.
  - "I opened a window. Now it's cold." → I opened a window. Now it's cold.
  - "I gave up. Blankets." → I gave up. Blankets.
  - "I smell like a kipper." → I smell like a kipper.
  - "Just smile" → A quiet fire says enough.
- *after a long quiet:* (says nothing)
- *goodbye:* Safe steps back to the road.

## 3. Asked everything (call D)
_a regular he has asked every question; the old ones come back with their reply in view_ · offered: things fox, toast, thumb, roof, sitters, knock; questions a=callback:road.from (callback), b=road.from (again), c=fire.warm (again), d=callback:tastes.boots (callback)

**Lets them in:** yes · **check:** True · **tokens:** 1830 his model, 431 check

- *as they sit:* Come in, take a seat by the fire. The stone's warm enough for both of us.
- *Ask about the fox that went by* → The fox slipped past the broken wall last night.
- *Toast a bit of bread on the fire* → Bread catches fire quick, don't overdo it.
- *Ask how he measures stone with his thumb* → I press my thumb to the stone, feel the grain.
- *Look up at the hole in the roof* → That hole is old, keeps the rain out most days.
- *Ask if anyone else sat here today* → Just you and me today.
- *Knock on the log you're sitting on, to hear if it's hollow* → It sounds hollow, like old wood.
- his question: none (or a piece missing)
- a second: none (or a piece missing)
- *after a long quiet:* The fire's still, the night is quiet.
- *goodbye:* Take care on the road.

## 4. Morning rain
_a newcomer on a wet morning_ · offered: things weather, shape, made, sitters, roof, sparks; questions a=tastes.crust (fresh), b=sky.jar (fresh), c=fire.feed (fresh)

**Lets them in:** yes · **check:** True · **tokens:** 1294 his model, 465 check

- *as they sit:* Come in, the fire's warm enough for two
- *Say something about the rain* → Rain keeps the stone from cracking
- *Ask what shape the fire is making* → Looks like a flat pancake today
- *Ask to see the last thing he made* → Just finished a little glass shard sculpture
- *Ask if anyone else sat here today* → Only one before you, they left early
- *Look up at the hole in the roof* → That hole's a reminder to fix the roof soon
- *Point at the sparks* → Little fireworks for the night
- **his question [b, fresh]:** Smell that? Woodsmoke. What smell would you keep in a jar, if you could?
  - "Rain on dry ground." → Rain on dry ground, huh? Good choice
  - "Pine trees." → Pine trees, fresh. Nice
  - "This. Woodsmoke." → This. Woodsmoke. Classic
  - "Old books." → Old books, quiet
  - "Just smile" → Quiet, then.
- a second: none offered
- *after a long quiet:* (says nothing)
- *goodbye:* Take care, keep dry

## 5. A being came today
_the Low Crawl came today; candles were lit at the gate_ · offered: things candles, thumb, sparks, roof, sitters, ash; questions a=sky.stars (fresh), b=tastes.hour (fresh), c=hands.mended (fresh)

**Lets them in:** yes · **check:** True · **tokens:** 1356 his model, 488 check

- *as they sit:* Come in, the fire's warm enough for two.
- *Ask about the candles at the gate* → They barely hold the night, just a flicker.
- *Ask how he measures stone with his thumb* → I press the stone, thumb tells me if it's still solid.
- *Point at the sparks* → Those are just the fire's jokes, short and bright.
- *Look up at the hole in the roof* → That's the hole that lets the sky in.
- *Ask if anyone else sat here today* → Only one before you, left when the night grew thin.
- *Draw something in the ash with a stick* → You can draw anything, it erases when the fire sighs.
- **his question [b, fresh]:** Morning person, or night person?
  - "Night." → Night, huh? The dark's honest.
  - "The bit between. Dusk." → Dusk works, it's the in‑between.
  - "Afternoon, actually." → Afternoon? You must like the sun.
  - "Whichever has breakfast." → Breakfast at any hour, I get it.
  - "Just smile" → A smile says it all.
- a second: none offered
- *after a long quiet:* (says nothing)
- *goodbye:* Safe steps on the broken stair, see you.

## 6. His own name for them
_a regular he calls 'the lantern one', notes 4+ days old (callbacks)_ · offered: things roof, thumb, story, sitters, fox, feet; questions a=callback:road.lantern (callback), b=road.why (fresh), c=tastes.walksong (fresh), d=callback:night.sleep (callback)

**Lets them in:** yes · **check:** True · **tokens:** 1830 his model, 402 check

- *as they sit:* Sure, step inside. The fire's warm enough.
- *Look up at the hole in the roof* → It's a hole, but the stone holds.
- *Ask how he measures stone with his thumb* → I line it up with my thumb, just enough.
- *Ask him for a story* → I once found a cracked mug that sang when cracked.
- *Ask if anyone else sat here today* → One before you, left a broken glass.
- *Ask about the fox that went by* → Saw a red fox dart past the east wall.
- *Stretch your feet out to the fire* → Your feet warm the stones.
- his question: none (or a piece missing)
- a second: none (or a piece missing)
- *after a long quiet:* (says nothing)
- *goodbye:* Safe travels, lantern one.

Spent: 11966 tokens in all; per sitting 1654, 2216, 2261, 1759, 1844, 2232.
