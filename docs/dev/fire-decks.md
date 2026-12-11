# The fire, round 2: the decks (approved; BUILT 2026-12-11)

The approved plan is in the visitors' book §11. These are the hand-written words for it: **his questions**
for the visitor (each with the fixed replies they can pick), **things you do**, and **what's in the room now**.
Built 2026-12-11 (visitors' book §12). The words live in `brain/fire_deck.json`; this page is made from it.

## How a sitting would go (still one AI call)

1. He lets them in or not (his choice) and says something as they sit.
2. The visitor sees **3 picks** at a time, drawn from *things you do* and *what's in the room now*, plus
   *Sit quietly a while* and *Say goodnight*. A used pick is replaced by a fresh one.
3. Partway through, **he asks them one question**. They see 4 of its replies, pick one, and he reacts.
   His reaction to each of the 4 is written in the same call (~60 tokens each), so there's no wait and no
   second call.
4. The reply goes to being known as a plain note on what they told him (in italics below),
   e.g. "by the fire: came from the coast". Next time he can bring it up himself, and some
   replies unlock a **follow-up** question for that visitor only.

**What the code guarantees (selftest):** never the same question twice to one visitor; follow-ups only
after their reply; every question has 6-8 replies, of which 4 are shown, picked at random; no question
matches a question card; the conditions (night, rain, the cat being in...) are read from the live world.

## The keeper's calls (2026-12-11)

- **A. He picks the question: YES.** The code offers him 3 he hasn't asked this visitor (an unlocked
  follow-up always among them); he chooses one, or none.
- **B. "Just smile" always there: YES.** A 5th reply under the 4; nothing is remembered; he reacts to the quiet.
- **C. At most one fresh question a sitting.** A second only if it's a callback or a follow-up (so only for
  someone who has answered him before), after the visitor has stayed a while and done a few things, and he
  chooses to ask it.
- **Depth (keeper, 2026-12-11):** he calls regulars by his own name for them; he's told the notes from their
  past replies; callback questions that fit any past reply; second-level follow-ups; he remembers what he told
  them; callbacks and follow-ups only for someone who has come on 3+ days.
- **D. When a regular has had every question: YES, the old ones come back** with their past reply in view
  ("You said you came from the coast. Still true?").


## For review: callbacks and second-level follow-ups (DRAFT, 2026-12-11)

Both only for **regulars** (came on 3+ days) and only as the sitting's **second** question (call C: after a while,
after a few things done, his choice). One AI call a sitting still; these add nothing but the lines below.

### Callbacks: he brings back something they told him before

- **How it works.** Each reply below carries a **family** (after the ·): *still* (something lasting about them),
  *since* (something they're working at, hoping for, or haven't done yet), *again* (something that happened on the
  road once). Replies with no family never come back as a callback (120 of them: one-off moments and opinions about
  his keep or the fire).
- **He words the opening line himself** in the sitting's call, told the old note and its family ("Still just down
  the road, are you?"); the visitor's replies are the family's fixed ones below (4 shown + *Just smile*).
  *Why:* a fixed template would have to quote the note ("you came from the coast") and the notes are written about
  them ("carries their grandmother's lantern"), so a template reads wrong for about 3 in 4 of the notes that can come back (214 of 287); his own line
  reads right and is never the same twice. *Trade-off:* it's his words, so it can drift a little from the note
  (the check still screens it), and the fixed replies have to fit any opener, so they are general ones.
- **What's kept:** a new note beside the old one ("came from the coast, still"); the old one stays.
- **Rules (code):** only notes from a sitting **2+ days ago**; each note called back **once**; a reply that has a
  follow-up waiting gets the follow-up first, never a callback; the code offers him the callback among his 3
  (call A), so he may pass it by.
- Different from **call D** (old questions come back once a regular has had every question): D asks the same
  question again with the old reply in view; callbacks pick up one note at any time after 3 days.

**still** (211 replies): something lasting about them: home, habits, things they keep, what they're like. He might say: "Still just down the road, are you?" / "That smoky fire of yours. Still at it?" / "You still a morning person?"
- Still true. → *{note}, still*
- More than ever. → *{note}, more than ever*
- Less than before. → *{note}, less so now*
- Not any more. → *{note} once, not any more*
- Mostly. Some days not. → *{note}, most days*
- It changed. That's a long story. → *{note}, but it changed since*
- You remembered that? → *was surprised he remembered: {note}*

**since** (28 replies): something they're working at, learning, hoping for, or haven't done yet. He might say: "The bread. Any good yet?" / "That letter you were carrying. Sent it?" / "Still meaning to see a desert?"
- Getting there. → *{note}: getting there*
- Better than last time. → *{note}: better now*
- I did it! → *{note}: done it*
- Not started yet. → *{note}: not started yet*
- Worse, somehow. → *{note}: going worse*
- I gave up. For now. → *{note}: gave up for now*
- You remembered! → *was glad he remembered: {note}*

**again** (48 replies): something that happened to them on the way here once. He might say: "Any hares on the road this time?" / "Get lost on the way again?" / "That goose follow you up again?"
- Again! Nearly the same. → *{note}, and again later*
- Not this time. → *{note} once, not since*
- I looked for it all the way. → *looked out for it again: {note}*
- I tell people about that. → *tells people: {note}*
- I'd forgotten that! → *had forgotten: {note}*
- Something stranger, this time. → *{note}, and something stranger since*

### Second-level follow-ups (16)

A follow-up to a follow-up's reply, for that visitor only, never in the same sitting as the reply that unlocks it.
Depth stops at two. They are listed at the end of his questions (marked *after* the follow-up and reply).


## His questions (95: 64 for anyone, 15 follow-ups, 16 second-level; 594 replies)

Each reply: what the visitor says → *what being known keeps of it* · its callback family, if any.

### The road here

**Where did you walk in from?**
- From the coast. → *came from the coast* · still
- Over the hills. → *came over the hills* · still
- From the city. Too loud there. → *came from a loud city* · still
- From the woods. → *came through the woods* · still
- From a town a long way off. → *came from a far town* · still
- Just down the road. → *lives close by* · still
- Somewhere flat and windy. → *came from flat, windy country* · still
- I've lost track, honestly. → *lost track of where they came from*

**Long walk?**
- Long enough. My feet say so. → *had sore feet from the walk* · again
- Short. I wasn't far. → *had a short walk* · again
- I took the slow way on purpose. → *took the slow way on purpose* · again
- I got lost twice. → *got lost twice on the way* · again
- I ran the last bit. → *ran the last stretch* · again
- I rode most of it on a cart. → *rode in on a cart* · again
- It felt short. I was thinking. → *walked in thinking* · again

**See anything on the road worth telling?**
- A hare, sitting very still. → *saw a hare on the road* · again
- A cart with one wheel missing. → *saw a cart missing a wheel* · again
- Nothing but fog. → *walked through fog* · again
- Crows arguing on a fence. → *saw crows arguing* · again
- A stone shaped like a boot. → *found a boot-shaped stone* · again
- Your tower, from very far off. → *saw his tower from far off* · again
- A lost glove on a post. → *saw a lost glove on a post* · again

**What's the heaviest thing you're carrying?**
- Just this lantern. → *carries only their lantern* · still
- Bread, mostly. → *carries bread*
- A book I keep not reading. → *carries a book they never read* · since
- Too many pebbles. → *carries too many pebbles* · still
- A letter I haven't sent. → *carries a letter they haven't sent* · since
- Nothing. I travel light. → *travels light* · still
- My own feet, it feels like. → *was tired from the road*

**What brings you up this way?**
- I heard there was a knight. → *came because they'd heard of him*
- I was passing and saw the light. → *saw his light while passing*
- I wanted to see the keep. → *came to see the keep*
- I come by when I can. → *comes by when they can* · still
- I needed somewhere quiet. → *wanted somewhere quiet* · still
- I followed the fox, honestly. → *followed the fox here* · again
- No reason. My feet chose. → *came for no reason*

**That lantern of yours. Where'd you get it?**
- Made it myself. → *made their own lantern* · still
- It was my grandmother's. → *carries their grandmother's lantern* · still
- Found it in a ditch. Still works. → *found their lantern in a ditch* · still
- Traded a good knife for it. → *traded a knife for their lantern* · still
- It came with the cloak. → *got their lantern with the cloak* · still
- A pedlar sold it to me. → *bought their lantern from a pedlar* · still

**Do you know your way back in the dark?** *(at night)*
- I'll follow the road. → *will follow the road home*
- I count the trees. → *counts trees to find the way* · still
- Not really. I'll manage. → *wasn't sure of the way back*
- The lantern knows. → *trusts their lantern* · still
- I'll wait for the moon. → *waits for the moon to walk* · still
- I've done it a hundred times. → *knows the way well*

**Did the rain catch you?** *(after rain today)*
- Soaked through. → *got soaked on the way* · again
- I hid under a tree for a while. → *sheltered under a tree* · again
- Only the last mile. → *got caught at the end* · again
- I like walking in rain. → *likes walking in rain* · still
- My boots are full of it. → *had boots full of rain* · again
- It missed me. Lucky. → *stayed dry* · again

**Snow on the road?** *(after snow today)*
- Up to my knees. → *waded through knee-deep snow* · again
- Just a dusting. → *found only a dusting* · again
- I made one snowball. Only one. → *made one snowball* · again
- I followed someone's old footprints. → *followed old footprints in the snow* · again
- I slipped on the hill. Twice. → *slipped twice on the hill* · again
- It squeaked under my boots. → *heard the snow squeak* · again

**That wind try to take your hood?** *(on a windy day)*
- It did. I chased it down. → *chased their hood in the wind* · again
- I held on with both hands. → *held on to their hood* · again
- I walked backwards half the way. → *walked backwards into the wind* · again
- It pushed me here faster. → *got pushed along by the wind* · again
- I don't mind wind. → *doesn't mind wind* · still
- My lantern nearly went out. → *nearly lost their light* · again

**Where do you stop to rest, on a long road?**
- A big flat rock. → *rests on a flat rock* · still
- Under an old oak. → *rests under an oak* · still
- I don't stop. → *never stops on the road* · still
- A bridge, to watch the water. → *rests on bridges* · still
- Wherever my feet give up. → *rests where their feet give up* · still
- Here, it seems. → *rests at the keep* · still

### Home

**Do you have a fire like this at home?**
- A bigger one. Sorry. → *has a bigger fire at home* · still
- A smaller one. → *has a smaller fire at home* · still
- Just a stove. → *has a stove at home* · still
- No fire. Lots of blankets. → *has blankets instead of a fire* · still
- Ours smokes. A lot. → *has a smoky fire at home* · still
- Ours never stays lit. → *can't keep their fire lit* · since
- About the same. Older stones. → *has a fire much like his* · still

**What's your place like?**
- Small and warm. → *has a small, warm home* · still
- Full of people. Loud. → *has a full, loud home* · still
- Quiet. → *has a quiet home* · still
- High up. Lots of stairs. → *lives up a lot of stairs* · still
- Near water. You hear it at night. → *lives near water* · still
- Messier than this. → *has a home messier than the keep* · still
- It has a leaky roof too. → *has a leaky roof too* · still

**Anything good just outside your door?**
- A crooked tree. → *has a crooked tree outside* · still
- A puddle that never dries. → *has a puddle that never dries* · still
- Other doors. → *lives among other doors* · still
- A field of nothing much. → *has a field outside* · still
- A wall. Like yours, but whole. → *has a whole wall outside* · still
- A road, going somewhere. → *lives by a road* · still
- A bench I never sit on. → *has a bench they never use* · still

**Anyone keeping your place warm while you're out?**
- A cat. → *has a cat at home* · still
- A dog who'll be cross I'm late. → *has a dog at home* · still
- My family. → *has family at home* · still
- Nobody. I like coming back to quiet. → *likes coming home to quiet* · still
- A pot of soup, I hope. → *left soup on at home*
- Plants. They don't say much. → *has plants at home* · still
- A kettle that shrieks. → *has a shrieking kettle* · still

**What's for supper, where you're going?**
- Soup. Always soup. → *always has soup* · still
- Bread and cheese. → *has bread and cheese for supper* · still
- Whatever's left. → *eats whatever's left* · still
- Something burnt, probably. → *tends to burn supper* · still
- I'll be too tired to eat. → *will be too tired for supper*
- Porridge. Don't judge. → *has porridge for supper* · still
- Someone else is cooking. Lucky me. → *has someone cooking for them* · still

**Anything broken at your place?**
- A chair with three good legs. → *has a chair with three good legs* · still
- The door sticks. → *has a sticking door* · still
- A cracked cup I still use. → *still uses a cracked cup* · still
- The clock. It's been four o'clock for years. → *has a clock stuck at four* · still
- The roof, a bit. → *has a roof that leaks a bit* · still
- Nothing. Suspicious, isn't it? → *has nothing broken at home*
- My patience, some days. → *runs short of patience* · still

**What do you fall asleep to?**
- Rain on the roof. → *falls asleep to rain* · still
- Someone snoring. → *sleeps through snoring* · still
- The sea. → *falls asleep to the sea* · still
- Nothing. Total quiet. → *sleeps in quiet* · still
- A ticking clock. → *falls asleep to a clock* · still
- Wind in the trees. → *falls asleep to the wind* · still
- My own humming. → *hums themselves to sleep* · still

### Hands and making

**Do you make things?**
- Bread. Does that count? → *bakes bread* · since
- I knit. Badly. → *knits, badly* · since
- I carve little animals. → *carves little animals* · since
- I draw. → *draws* · since
- I fix things, mostly. → *fixes things* · since
- Not yet. I'd like to. → *wants to start making things* · since
- I make a mess. Reliably. → *makes a mess* · still
- Songs, sometimes. → *makes up songs* · since

**Last thing you mended?**
- A sock. → *mended a sock*
- A fence. → *mended a fence*
- A friend's cart wheel. → *mended a cart wheel*
- A torn page. → *mended a torn page*
- A chair leg. It still wobbles. → *mended a chair leg that still wobbles* · still
- Nothing. I glue things and hope. → *glues things and hopes*
- A cup. Gold in the cracks. → *mended a cup with gold* · still

**If you could borrow one thing off my bench, what would it be?**
- The little hammer. → *wanted his little hammer*
- The saw. → *wanted his saw*
- A glass shard. Just one. → *wanted one of his glass shards*
- Nothing. I'd break it. → *wouldn't borrow anything*
- The measuring string. → *wanted his measuring string*
- Your thumb, for measuring. → *wanted his measuring thumb*

**What are your hands good at?**
- Holding warm cups. → *is good at holding warm cups* · still
- Knots. → *is good at knots* · still
- Climbing trees. → *is good at climbing trees* · still
- Kneading dough. → *is good at kneading dough* · still
- Drawing straight lines. → *draws straight lines* · still
- Catching things before they fall. → *catches things before they fall* · still
- Nothing yet. They're learning. → *has hands still learning* · since

**Are you a slow, careful worker, or a quick one?**
- Slow and careful. → *works slow and careful* · still
- Quick, then I fix it after. → *works fast and fixes after* · still
- Depends on the day. → *works by the day* · still
- I start lots. Finish few. → *starts more than they finish* · still
- Patient, but only with wood. → *is patient with wood* · still
- I hum until it's done. → *hums while working* · still

**Anything you're learning these days?**
- To cook. Slowly. → *is learning to cook* · since
- To read better. → *is learning to read better* · since
- To play a whistle. → *is learning the whistle* · since
- Patience. → *is learning patience* · since
- Knots. → *is learning knots* · since
- To draw horses. They're hard. → *is learning to draw horses* · since
- The paths up to your keep. → *is learning the paths to the keep* · since

### The keep, through your eyes

**What did you notice first, coming in?**
- The fire. → *noticed the fire first*
- The hole in the roof. → *noticed the roof first*
- How quiet it is. → *noticed the quiet*
- The tower. → *noticed the tower*
- The glass on the table. → *noticed his glass*
- The cold. → *noticed the cold*
- You. Sorry. → *noticed him first*

**If you had one afternoon here, what would you fix?**
- The roof. Obviously. → *would fix the roof*
- The east wall. → *would fix the east wall*
- The broken stair. → *would fix the broken stair*
- Nothing. I like it cracked. → *likes the keep cracked*
- The door hinge. It squeals. → *would fix the door hinge*
- The shelf. It's in your name. → *would fix the broken shelf*
- I'd just sweep. → *would sweep*

**Does the keep feel cold to you, or just old?**
- Just old. Kindly old. → *finds the keep kindly old*
- Cold. Very cold. → *finds the keep cold*
- Neither. It feels lived in. → *finds the keep lived in*
- A bit lonely. → *finds the keep a bit lonely*
- Safe, somehow. → *finds the keep safe*
- Draughty. Sorry. → *finds the keep draughty*

**Pick a stone in that wall. Any one. What would you call it?**
- Old Grey. → *named a stone Old Grey*
- The Lumpy One. → *named a stone The Lumpy One*
- Wobble. → *named a stone Wobble*
- Biscuit. → *named a stone Biscuit*
- Sir Stone. → *named a stone Sir Stone*
- Stone. It's a stone. → *wouldn't name a stone*
- The Brave One. → *named a stone The Brave One*

**There's a new thing on the bench. What do you make of it?** *(he made something today)*
- It's lovely. → *liked his new work*
- What is it? → *asked what his new work was*
- It looks sturdy. → *found his new work sturdy*
- It's a bit wonky. → *found his new work wonky*
- I'd trade for that. → *would trade for his work*
- Can I hold it? → *wanted to hold his new work*

**Hear that creak? What do you think it is?**
- The roof settling. → *blamed the roof for a creak*
- The fox on the wall. → *blamed the fox for a creak*
- The cold in the beams. → *blamed the cold for a creak*
- Something old, stretching. → *thought something old was stretching*
- Your knees. → *blamed his knees for a creak*
- I didn't hear anything. → *didn't hear the creak*

### The fire

**What do you see when you stare into a fire?**
- Little cities. → *sees cities in a fire* · still
- Faces. Friendly ones. → *sees friendly faces in a fire* · still
- Nothing. It's just nice. → *sees nothing, just likes it* · still
- Dragons, obviously. → *sees dragons in a fire* · still
- Old days. → *sees old days in a fire* · still
- Tomorrow's chores. → *sees chores in a fire* · still

**If you were feeding this fire, what would you give it?**
- Pine. It crackles. → *would feed it pine*
- Oak. It lasts. → *would feed it oak*
- Old letters. → *would feed it old letters*
- Nothing. It's had enough. → *would let the fire rest*
- Whatever's driest. → *would feed it the driest wood*
- A pine cone, for the smell. → *would feed it a pine cone*

**I talk to the fire sometimes. Do you talk to anything that can't answer?**
- My plants. → *talks to plants* · still
- My cooking pot. → *talks to their cooking pot* · still
- The moon. → *talks to the moon* · still
- The road, when it's long. → *talks to the road* · still
- Never. Well. Sometimes. → *admits to talking to things* · still
- My shoes, when they hurt. → *scolds their shoes* · still

**Warm enough?**
- Toasty. → *was warm enough*
- My front is. My back isn't. → *had a warm front and a cold back*
- Getting there. → *was warming up*
- Too warm, actually. → *was too warm*
- My feet are still out on the road. → *still had cold feet*
- I could sit here all night. → *could sit by the fire all night*

### Sky, dark and far places

**Moon's out. Do you look at it much?** *(moon up)*
- Every night. → *looks at the moon every night* · still
- Only when it's full. → *watches the full moon* · still
- I talk to it. → *talks to the moon* · still
- Never thought to. → *rarely looks at the moon* · still
- It followed me here. → *was followed by the moon* · again
- Tonight it looks like a cracked plate. → *thought the moon looked like a cracked plate*

**If you had to walk all day in rain or in snow, which one?**
- Rain. → *would walk in rain* · still
- Snow. → *would walk in snow* · still
- Neither. I'd stay in. → *would stay in* · still
- Fog. Is fog allowed? → *would pick fog* · still
- Hail, for the noise. → *would pick hail* · still
- Snow, but only the first hour. → *likes fresh snow* · still

**Does the dark bother you?**
- Not with a lantern. → *is fine in the dark with a lantern* · still
- A little. → *is a bit wary of the dark* · still
- I like it. Things are quieter. → *likes the dark* · still
- Only on the hill road. → *dislikes the hill road at night* · still
- It used to. → *used to fear the dark* · still
- The dark's fine. It's the noises. → *minds night noises* · still

**Ever been somewhere really far?**
- Once, to the sea. → *went to the sea once*
- Over the mountains. → *crossed the mountains*
- Not yet. Someday. → *hopes to travel far* · since
- Here feels far enough. → *finds the keep far enough* · still
- In my head, all the time. → *travels in their head* · still
- Across a lake, on a raft. → *crossed a lake on a raft*

**Is there a place you'd like to see someday?**
- The top of a mountain. → *wants to climb a mountain* · since
- A castle. A whole one. → *wants to see a whole castle* · since
- The far north, where it's light at night. → *wants to see the far north* · since
- A desert. → *wants to see a desert* · since
- The bottom of the sea. → *wants to see the sea floor* · since
- I'm happy here. → *is content where they are* · still

**Ever tried counting stars?** *(at night)*
- I got to forty. → *counted forty stars* · since
- I fell asleep trying. → *fell asleep counting stars* · still
- I count the dark bits instead. → *counts the dark between stars* · still
- No. Too many. → *won't count stars* · still
- I name them instead. → *names stars* · still
- Only from a roof. → *counts stars from a roof* · still

**Do you keep anything for luck?**
- A smooth pebble. → *keeps a lucky pebble* · still
- A button. → *keeps a lucky button* · still
- A bent nail. → *keeps a lucky bent nail* · still
- No. Luck finds me. → *keeps nothing for luck* · still
- A feather. → *keeps a lucky feather* · still
- A bit of blue glass. → *keeps blue glass for luck* · still

**Smell that? Woodsmoke. What smell would you keep in a jar, if you could?**
- Bread baking. → *would keep the smell of bread*
- Rain on dry ground. → *would keep the smell of rain*
- Pine trees. → *would keep the smell of pine*
- This. Woodsmoke. → *would keep woodsmoke*
- Oranges. → *would keep the smell of oranges*
- Old books. → *would keep the smell of old books*
- Snow. If snow smells. → *would keep the smell of snow*

### Company on the road

**Did anything follow you up the road?**
- A cat, for a bit. → *was followed by a cat* · again
- A goose. It was angry. → *was followed by an angry goose* · again
- Only my shadow. → *was followed by their shadow* · again
- A moth, for the lantern. → *was followed by a moth* · again
- The fox, I think. → *was followed by the fox* · again
- Nothing. I checked. → *checked nothing followed* · again

**Do you walk alone, mostly?**
- Mostly. I like it. → *walks alone by choice* · still
- With a dog, usually. → *walks with a dog* · still
- With friends, but not tonight. → *usually walks with friends* · still
- I talk to myself, so not really. → *talks to themselves on the road* · still
- Always. → *always walks alone* · still
- I'd rather not. → *prefers company on the road* · still

**The cat's ignoring you. Don't take it personally. Do cats like you?** *(the cat is in)*
- They love me. → *is loved by cats* · still
- They put up with me. → *is put up with by cats* · still
- Not even a little. → *is avoided by cats* · still
- I'm more of a dog person. → *prefers dogs* · still
- This one will come round. → *thinks the cat will come round* · still
- I'll ignore it back. → *ignores cats back* · still

**Seen the fox? It trots past the east wall most evenings.**
- I saw it! → *saw the fox* · again
- Only its tail. → *saw the fox's tail* · again
- I heard it bark. → *heard the fox bark* · again
- No. Is it friendly? → *hasn't seen the fox* · since
- It looked at me like I owed it something. → *got a look from the fox* · again
- I think one lives near me. → *has a fox near them* · still

**Do you visit many places, or just this one?**
- Just this one. → *visits only the keep* · still
- Lots. This is the best one. → *likes the keep best of many* · still
- A few. → *visits a few places* · still
- You and the baker. → *visits him and the baker* · still
- I'm usually the one visited. → *usually has visitors* · still
- First visit anywhere in ages. → *rarely goes visiting* · still

### Sleep and waking

**Do you sleep well?**
- Like a stone. → *sleeps like a stone* · still
- Badly. I count things. → *sleeps badly, counting things* · still
- Only after midnight. → *sleeps late* · still
- I wake up early. Every day. → *wakes early every day* · still
- Depends on the wind. → *sleeps by the wind* · still
- I nap more than I sleep. → *naps more than sleeps* · still

**Do you remember your dreams?**
- Almost never. → *rarely remembers dreams* · still
- Every one. Too well. → *remembers every dream* · still
- Only the falling ones. → *remembers falling dreams* · still
- I dreamed of a keep like this once. → *once dreamed of a keep like this* · again
- Just bits. Colours. → *remembers colours from dreams* · still
- I dream about food. → *dreams about food* · still

**Bit late for walking, isn't it?** *(at night)*
- I like the road at night. → *likes the road at night* · still
- I couldn't sleep. → *couldn't sleep* · again
- I lost track of time. → *lost track of time*
- It's early for me. → *keeps late hours* · still
- I wanted to see the fire in the dark. → *came to see the fire in the dark*
- Says the knight who's awake. → *teased him for being awake*

**Early one. What got you up?** *(in the morning)*
- The birds. → *was woken by birds* · again
- Hunger. → *was woken by hunger* · again
- I always wake this early. → *always wakes early* · still
- I haven't slept yet. → *hadn't slept yet* · again
- I wanted the road to myself. → *wanted the road to themselves* · still
- A cold foot out of the blanket. → *was woken by a cold foot* · again

### Small tastes

**Morning person, or night person?**
- Morning. → *is a morning person* · still
- Night. → *is a night person* · still
- The bit between. Dusk. → *likes dusk best* · still
- Afternoon, actually. → *is an afternoon person* · still
- Whichever has breakfast. → *follows breakfast* · still
- Night, but I pretend I'm morning. → *is secretly a night person* · still

**Sweet tooth?**
- A terrible one. → *has a sweet tooth* · still
- Honey on everything. → *puts honey on everything* · still
- I prefer salty. → *prefers salty* · still
- Only apples. → *likes apples best* · still
- Cake, any day. → *loves cake* · still
- Sour, all the way. → *likes sour things* · still

**I keep broken glass. What do you keep that others throw away?**
- String. → *keeps string* · still
- Jars. → *keeps jars* · still
- Buttons. → *keeps buttons* · still
- Odd socks. → *keeps odd socks* · still
- Bent nails. → *keeps bent nails* · still
- Pretty stones. Sorry. → *keeps stones too* · still
- Nothing. I'm ruthless. → *keeps nothing* · still

**Know any songs for walking?**
- One. Over and over. → *knows one walking song* · still
- I hum, no words. → *hums on the road* · still
- Only sad ones. → *knows only sad songs* · still
- I whistle. Badly. → *whistles badly* · still
- I make them up. → *makes up walking songs* · still
- No. I count steps. → *counts steps when walking* · still

**Crust, or the soft middle?**
- Crust. → *eats the crust* · still
- The soft middle. → *likes the soft middle* · still
- Both at once. → *eats both at once* · still
- The crust goes to the birds. → *gives crusts to birds* · still
- Depends on the bread. → *decides by the bread* · still
- Toast. All of it. → *toasts it all* · still

**Your boots. Old or new?**
- Old. They know the way. → *wears old boots* · still
- New. They pinch. → *wears new boots that pinch* · since
- Borrowed. → *wears borrowed boots* · still
- One of each, honestly. → *wears mismatched boots* · still
- Patched more than once. → *wears patched boots* · still
- I'd rather be barefoot. → *would rather go barefoot* · still

**If you were a knight, what would you guard?**
- A bakery. → *would guard a bakery*
- A bridge. → *would guard a bridge*
- Your keep, while you nap. → *would guard his keep*
- A very old tree. → *would guard an old tree*
- Nothing. I'd just polish things. → *would just polish things*
- The road, so people get home. → *would guard the road*

**Are you a tidy one?**
- Very. It's a problem. → *is very tidy* · still
- Piles. I know where everything is. → *keeps piles* · still
- Not at all. → *isn't tidy* · still
- Only when guests come. → *tidies for guests* · still
- Tidier than your bench. → *teased him about his bench*
- I'm trying. → *is trying to be tidy* · since

**Are you brave about spiders?**
- Very brave. → *is brave about spiders* · still
- I carry them outside. → *carries spiders outside* · still
- I scream. Quietly. → *screams at spiders, quietly* · still
- Spiders are fine. Moths, no. → *minds moths, not spiders* · still
- We have an understanding. → *has an understanding with spiders* · still
- Depends how many legs. → *counts the legs first* · still

### The season

**What's the best thing about winter, if anything?** *(Dec-Feb)*
- Snow days. → *likes snow days*
- Hot soup. → *likes winter soup*
- Long nights. → *likes long nights*
- Nothing. I'm waiting for spring. → *waits for spring*
- Frost on the windows. → *likes frost on windows*
- Fires like this one. → *likes winter fires*

**Spring's coming in. What do you notice first?** *(Mar-May)*
- The mud. → *notices the mud*
- Birds, early. → *notices the birds*
- The light staying longer. → *notices the longer light*
- Green bits everywhere. → *notices the green*
- I sneeze. → *sneezes in spring*
- Lambs, if I'm lucky. → *notices the lambs*

**Summer road. Too hot for walking?** *(Jun-Aug)*
- Far too hot. → *finds summer too hot*
- I walk at dusk instead. → *walks at dusk in summer*
- I love it. → *loves summer walking*
- Only uphill. → *minds summer hills*
- I stop at every stream. → *stops at every stream*
- I bring a big hat. → *wears a big hat*

**Leaves coming down. Do you kick through them?** *(Sep-Nov)*
- Every pile. → *kicks every pile*
- Only the dry ones. → *kicks only dry leaves*
- I collect the red ones. → *collects red leaves*
- No. They hide puddles. → *avoids leaf piles*
- I rake. Somebody has to. → *rakes leaves*
- I listen to them crunch. → *likes the crunch*

### Follow-ups (only after an earlier reply)

**You came from the coast, you said. Is the sea loud there?** *(after "Where did you walk in from?" → From the coast.)*
- Loud as anything. → *has a loud sea at home*
- Only in storms. → *has a sea loud only in storms*
- Like breathing. → *hears the sea like breathing*
- I stopped hearing it years ago. → *stopped hearing the sea*
- Loud, and full of gulls. → *lives with noisy gulls*
- Quiet today, I hope. → *hoped the sea was calm*

**Over the hills again? How's the hill road holding up?** *(after "Where did you walk in from?" → Over the hills.)*
- Muddy. → *found the hill road muddy*
- Steeper every time. → *finds the hill road steeper*
- Someone fixed a step. → *saw a step fixed on the hill road*
- Still there. Mostly. → *found the hill road holding*
- I found a shortcut. → *found a shortcut over the hills*
- A tree came down across it. → *saw a fallen tree on the hill road*

**Still the city? Is it as loud as you said?** *(after "Where did you walk in from?" → From the city. Too loud there.)*
- Louder. → *finds the city louder*
- Quieter at night. → *finds the city quieter at night*
- I found a quiet corner. → *found a quiet corner in the city*
- I miss it, now I'm here. → *misses the city*
- Carts, all day long. → *hears carts all day*
- I'm getting used to it. → *is getting used to the city*

**Your fire at home. Still smoking you out?** *(after "Do you have a fire like this at home?" → Ours smokes. A lot.)*
- Worse. → *has a smokier fire than ever*
- I cleaned the chimney. Better. → *cleaned their chimney*
- I opened a window. Now it's cold. → *traded smoke for cold*
- I gave up. Blankets. → *gave up on their fire*
- I smell like a kipper. → *smells of smoke*
- Someone fixed it for me. → *had their fire fixed*

**That chair with three good legs. Still standing?** *(after "Anything broken at your place?" → A chair with three good legs.)*
- Leaning. → *has a leaning chair*
- It fell. I sat on the floor. → *had their chair fall*
- I gave it a fourth leg. Wrong length. → *gave their chair a wrong-length leg*
- It's a stool now. → *turned their chair into a stool*
- I propped it with a stone. → *propped their chair with a stone*
- Nobody sits on it. It's art. → *keeps their chair as art*

**Your clock. Still four o'clock?** *(after "Anything broken at your place?" → The clock. It's been four o'clock for years.)*
- Still four. → *still has a clock at four*
- It's five now. Progress. → *has a clock at five now*
- I stopped looking at it. → *stopped looking at their clock*
- I opened it. Springs everywhere. → *opened their clock*
- I like it at four. → *likes their clock at four*
- It ticks, but goes nowhere. → *has a clock that ticks and goes nowhere*

**Carved any more little animals?** *(after "Do you make things?" → I carve little animals.)*
- A hedgehog. → *carved a hedgehog*
- A fox. It looks like a dog. → *carved a fox that looks like a dog*
- A cat. Yours, sort of. → *carved a cat like his*
- An owl with one eye. → *carved a one-eyed owl*
- A tiny knight. Don't ask who. → *carved a tiny knight*
- Nothing. I lost my knife. → *lost their carving knife*

**Still knitting badly?** *(after "Do you make things?" → I knit. Badly.)*
- Worse than ever. → *knits worse than ever*
- Better! A whole scarf. → *knitted a whole scarf*
- A sock with three holes. → *knitted a sock with three holes*
- The cat took the wool. → *lost their wool to a cat*
- I've moved on to string. → *moved on to string*
- Badly, but faster. → *knits badly but faster*

**That stone you named. Still in the wall. Anything you want me to tell it?** *(after "Pick a stone in that wall. Any one. What would you call it?" → Old Grey. / The Lumpy One. / Wobble. / Biscuit. / Sir Stone. / The Brave One.)*
- Hold steady. → *told their stone to hold steady*
- Sorry about the moss. → *apologised to their stone about the moss*
- Nothing. Stones know. → *left their stone be*
- Good work. → *praised their stone*
- Goodnight, from me. → *said goodnight to their stone*
- Don't let him wobble you. → *warned their stone about him*

**Your grandmother's lantern. Still burning well?** *(after "That lantern of yours. Where'd you get it?" → It was my grandmother's.)*
- Every night. → *keeps the lantern burning every night*
- It needs a new wick. → *needs a new wick*
- I polished it for the walk. → *polished the lantern for the walk*
- It flickers in the wind. → *has a lantern that flickers*
- I nearly dropped it on the hill. → *nearly dropped the lantern*
- Brighter than ever. → *has a lantern brighter than ever*

**The cat. Come round to you yet?** *(the cat is in)* *(after "The cat's ignoring you. Don't take it personally. Do cats like you?" → This one will come round.)*
- It blinked at me. Progress. → *got a blink from the cat*
- No. It's plotting. → *thinks the cat is plotting*
- It sat a bit closer. → *had the cat sit closer*
- It still ignores me. → *is still ignored by the cat*
- It yawned at me. → *got a yawn from the cat*
- I'll try again next time. → *keeps trying with the cat*

**Was the dog cross you were late, last time?** *(after "Anyone keeping your place warm while you're out?" → A dog who'll be cross I'm late.)*
- Very. It sulked. → *had a sulking dog*
- It forgave me for a biscuit. → *was forgiven by the dog for a biscuit*
- It didn't notice. → *wasn't noticed by the dog*
- It chewed my boot. → *had a boot chewed*
- It's by the door, waiting now. → *has a dog waiting by the door*
- It sends its regards. → *brought the dog's regards*

**How are the horses coming along?** *(after "Anything you're learning these days?" → To draw horses. They're hard.)*
- Better legs now. → *draws better horse legs*
- They still look like dogs. → *draws horses that look like dogs*
- I drew one that looks like you. → *drew a horse that looks like him*
- I've moved on to cows. → *moved on to drawing cows*
- I gave up. The horses won. → *gave up on horses*
- One good one. Out of fifty. → *drew one good horse in fifty*

**That blue glass you keep. Bring you any luck?** *(after "Do you keep anything for luck?" → A bit of blue glass.)*
- I found a coin the next day. → *found a coin after*
- Hard to say. → *can't tell about the luck*
- I lost it. Unlucky. → *lost their blue glass*
- It caught the sun. That was enough. → *had the glass catch the sun*
- It brought me here, maybe. → *thinks the glass brought them here*
- I gave a bit to a friend. → *shared the glass with a friend*

**Still sleeping like a stone?** *(after "Do you sleep well?" → Like a stone.)*
- Like a heavy one. → *sleeps like a heavy stone*
- More like a pebble lately. → *sleeps lighter lately*
- Like a stone in a river. Rolling. → *sleeps restlessly*
- Like a wall. → *sleeps like a wall*
- Like your east wall. Badly. → *sleeps like his east wall*
- Better than ever. → *sleeps better than ever*

### Second-level follow-ups (only after a follow-up reply)

**No sea up here. Do you miss the sound, this far inland?** *(after "You came from the coast, you said. Is the sea loud there?" → Loud as anything. / Like breathing. / I stopped hearing it years ago.)*
- A bit. Your fire does something like it. → *hears the sea in his fire*
- I hear it anyway, at night. → *hears the sea even away from it*
- Not yet. Ask me in a week. → *doesn't miss the sea yet*
- Your wind sounds close enough. → *finds his wind like the sea*
- I carry a shell for that. → *carries a sea shell*
- I like a rest from it. → *likes a rest from the sea*

**This shortcut of yours over the hills. A real path, or a goat's idea?** *(after "Over the hills again? How's the hill road holding up?" → I found a shortcut.)*
- A goat's idea. I trust the goat. → *follows a goat's path over the hills*
- A real path. Old stones on it. → *found an old stony path*
- It goes through a stream. → *crosses a stream on their shortcut*
- It's longer, but nicer. → *took a longer, nicer way*
- I'm keeping it secret a while. → *keeps their shortcut secret*
- I got lost on it once. → *got lost on their shortcut*

**That tree across the hill road. Anyone cleared it yet?** *(after "Over the hills again? How's the hill road holding up?" → A tree came down across it.)*
- Still there. I climb over. → *climbs over the fallen tree*
- Someone sawed a gap in it. → *saw a gap sawn in the fallen tree*
- I go round now. → *goes round the fallen tree*
- The goats use it as a bench. → *saw goats on the fallen tree*
- It's sprouting, lying down. → *saw the fallen tree sprouting*
- Gone. Like it never fell. → *found the fallen tree gone*

**Your quiet corner in the city. What's there?** *(after "Still the city? Is it as loud as you said?" → I found a quiet corner.)*
- A well nobody uses. → *has a quiet well in the city*
- A roof, if you climb. → *has a quiet roof in the city*
- A bench by a dry fountain. → *sits by a dry fountain*
- A library's back step. → *sits on a library step*
- One tree in a yard. → *has a quiet tree in the city*
- My room, shutters shut. → *shuts the city out*
- A wall a bit like yours. → *has a wall like his in the city*

**A clean chimney. What came out of it?** *(after "Your fire at home. Still smoking you out?" → I cleaned the chimney. Better.)*
- A bird's nest. Empty, luckily. → *found a nest in their chimney*
- Soot. A whole bucket. → *swept a bucket of soot*
- A very cross bird. → *let a cross bird out of the chimney*
- A lost spoon. Don't ask. → *found a spoon in their chimney*
- Years of old leaves. → *cleared years of leaves*
- Me, black all over. → *came out of it covered in soot*

**Your chair. Where does it stand, now it's done being a chair?** *(after "That chair with three good legs. Still standing?" → It's a stool now. / Nobody sits on it. It's art.)*
- By the window, catching light. → *keeps the old chair by the window*
- In a corner, being admired. → *keeps the old chair in a corner*
- The cat sleeps on it. → *has a cat sleeping on the old chair*
- Outside, holding up plants. → *uses the old chair for plants*
- Under the table. Hiding. → *keeps the old chair under the table*
- I sit on it anyway. Carefully. → *still sits on the old chair, carefully*

**All those springs. Did they go back in?** *(after "Your clock. Still four o'clock?" → I opened it. Springs everywhere.)*
- All but one. → *had one clock spring left over*
- None. It's a box now. → *turned the clock into a box*
- Yes. Now it runs backwards. → *has a clock running backwards*
- I keep them in a jar. → *keeps clock springs in a jar*
- One's under the bed. Still. → *lost a clock spring under the bed*
- It's four o'clock again. → *has the clock at four again*

**Your tiny knight. I won't ask who. Does he hold anything?** *(after "Carved any more little animals?" → A tiny knight. Don't ask who.)*
- A tiny hammer. → *carved the tiny knight a hammer*
- A bit of glass, painted on. → *gave the tiny knight a glass shard*
- Nothing. He's resting. → *carved the tiny knight resting*
- A lantern, like mine. → *carved the tiny knight a lantern*
- A cat, under one arm. → *carved the tiny knight holding a cat*
- His helmet. He took it off. → *carved the tiny knight with his helmet off*

**A whole scarf. How long did it come out?** *(after "Still knitting badly?" → Better! A whole scarf.)*
- Long enough to trip on. → *knitted a scarf long enough to trip on*
- Twice round the neck. → *knitted a scarf that goes twice round*
- Shorter at one end. Somehow. → *knitted a lopsided scarf*
- I'm wearing it. Look. → *wears the scarf they knitted*
- I gave it away. → *gave their scarf away*
- The cat has it now. → *lost their scarf to a cat*

**Your stone in my wall. Has it ever answered you back?** *(after "That stone you named. Still in the wall. Anything you want me to tell it?" → Hold steady. / Sorry about the moss. / Good work. / Goodnight, from me. / Don't let him wobble you.)*
- No. Stones are slow. → *says stones are slow to answer*
- Once. Very quietly. → *says their stone answered once*
- Give it a few years. → *gives their stone time*
- Tap it twice. That means yes. → *taught him a stone signal*
- It's shy. Like me. → *calls their stone shy, like them*
- It doesn't need to. → *doesn't need the stone to answer*

**That wick on your grandmother's lantern. Found a new one?** *(after "Your grandmother's lantern. Still burning well?" → It needs a new wick. / It flickers in the wind.)*
- Not yet. It still burns. → *hasn't replaced the wick yet*
- I made one from string. → *made a wick from string*
- A pedlar had one. → *bought a new wick*
- I trimmed the old one. Good as new. → *trimmed the old wick*
- It went out on the hill. I came anyway. → *walked here with the lantern out*
- Grandmother would know what to do. → *misses their grandmother's knack*

**The cat, coming round. Has it let you touch it yet?** *(after "The cat. Come round to you yet?" → It blinked at me. Progress. / It sat a bit closer.)*
- One finger. On the ear. → *got to touch the cat's ear*
- No. I'm not rushing it. → *isn't rushing the cat*
- It touched me. With its tail. → *got brushed by the cat's tail*
- It sat on my foot. → *had the cat sit on their foot*
- It left when I tried. → *had the cat leave when they reached*
- It purred. I think. → *maybe heard the cat purr*

**This dog of yours. What's it called?** *(after "Was the dog cross you were late, last time?" → It forgave me for a biscuit. / It's by the door, waiting now. / It sends its regards.)*
- Crumb. → *has a dog called Crumb*
- Pepper. → *has a dog called Pepper*
- Bramble. → *has a dog called Bramble*
- Sir Woof. Not my idea. → *has a dog called Sir Woof*
- It doesn't come to names. → *has a dog that ignores names*
- Dog. Just Dog. → *has a dog called Dog*

**A horse that looks like me. Is that good, for the horse?** *(after "How are the horses coming along?" → I drew one that looks like you.)*
- The horse doesn't mind. → *says the horse doesn't mind*
- It has your shoulders. → *drew a horse with his shoulders*
- It's the best one I've done. → *calls that horse their best*
- It looks a bit worried. → *drew a worried-looking horse*
- It's guarding a little keep. → *drew the horse guarding a keep*
- It's on my wall at home. → *hung that horse on their wall*

**When your blue glass catches the sun, what does it throw on the wall?** *(after "That blue glass you keep. Bring you any luck?" → It caught the sun. That was enough. / It brought me here, maybe.)*
- A little blue pool. → *sees a pool of blue light*
- Blue, with a green edge. → *sees blue with a green edge*
- It makes the wall look like water. → *sees water on the wall*
- Something like your shards. → *likens it to his shards*
- Only in the morning. → *gets the blue light only in the morning*
- The cat chases it. → *has a cat chasing the blue light*

**Sleeping lighter, you said. Just the nights, or something on your mind?** *(after "Still sleeping like a stone?" → More like a pebble lately. / Like a stone in a river. Rolling.)*
- Just the nights. Long ones. → *sleeps lighter in the long nights*
- A bit on my mind. It'll pass. → *had something on their mind*
- The wind keeps me up. → *is kept up by the wind*
- Better since I sat here last. → *slept better after sitting here*
- A neighbour's dog. All night. → *is kept up by a neighbour's dog*
- Your fire helps. I'll sit longer. → *finds his fire helps*

## Things you do (26)

He sees what they did and answers in his own way. He can say no (the bench), or take the stick and set it aside. Each needs a small motion for the guest on the page (the *shows* column).

| Button | When | Shows | Remembers |
|---|---|---|---|
| **Give or show** | | | |
| Hand him a stick for the fire | any time | the guest takes a stick from the pile and holds it out; if he takes it, it goes on the fire | handed him a stick for the fire |
| Toast a bit of bread on the fire | any time | the guest holds a crust on a stick over the flames | toasted bread on his fire |
| Hold up your lantern for him to see | any time | the guest lifts the lantern; its light brightens | showed him their lantern |
| Show him a pebble from the road | any time | the guest holds out a small stone on an open hand | showed him a pebble from the road |
| Show him a bit of blue glass you found | any time | a small blue glint in the guest's hand | showed him a bit of blue glass |
| **Warm up, settle** | | | |
| Warm your hands | any time | the guest holds both hands toward the fire | warmed their hands |
| Stretch your feet out to the fire | any time | the guest's boots slide toward the hearth | stretched their feet to the fire |
| Shake the wet off your cloak | rain or snow now | the guest shakes the cloak; a few drops fall | shook the wet off their cloak |
| Close your eyes a while | any time | the guest's head tips down a little | rested their eyes |
| Hum something quiet | any time | small notes drift up from the guest | hummed by the fire |
| **Look and listen** | | | |
| Point at the sparks | the fire is high | the guest points; a few extra sparks rise | pointed at the sparks |
| Ask what shape the fire is making | any time | the guest leans in to look | asked what shape the fire was making |
| Look up at the moon through the roof | moon up | the guest's head turns up to the gap | looked at the moon with him |
| Watch the snow drift in through the roof | snowing now | the guest looks up; a few flakes fall near the hearth | watched the snow fall in |
| Listen to the rain on the roof | raining now | the guest tilts their head | listened to the rain with him |
| Listen to the wind with him | windy now | the guest's hood stirs | listened to the wind with him |
| Wave at the cat | the cat is in | the guest gives a small wave toward the cat | waved at the cat |
| **Ask him** | | | |
| Ask to see the last thing he made | he made something lately | the guest nods toward the bench | asked to see his work |
| Offer to help at the bench | a project on his bench | the guest half stands, nodding at the bench (he may say no) | offered to help at the bench |
| Ask him for a story | evening or night | the guest settles back on the log | asked him for a story |
| Ask how he measures stone with his thumb | any time | the guest holds up a thumb | asked about measuring with a thumb |
| Ask what's on his list today | any time | the guest leans in | asked about his list |
| Tell him the fire's doing good work | any time | the guest nods at the fire | praised the fire |
| Knock on the log you're sitting on, to hear if it's hollow | any time | the guest raps their knuckles on the side of the log beside them | knocked on the log by his fire |
| Count the steps on the broken stair with him | any time | the guest looks over at the stair, counting | counted the stair steps with him |
| Draw something in the ash with a stick | any time | the guest scratches a shape at the hearth's edge | drew in the ash |

## What's in the room now (14)

Built from the live world each sitting; only the ones that are true right now are offered. {braces} are filled in (the jester, full moon, the glass-shard lamp, the gale...).

| Button | When | Remembers |
|---|---|---|
| Ask about the {being} that came today | a being came today | asked about the {being} |
| Ask how the lake was | he went to the lake today | asked about the lake |
| Ask about the fish he caught | he caught a fish today | asked about his fish |
| Ask about the trees beyond the walls | he went to the trees today | asked about the trees |
| Ask about the fox that went by | the fox went by today | asked about the fox |
| Look at the {phase} moon | moon up | looked at the {phase} moon with him |
| Look up at the hole in the roof | any time | looked at the hole in his roof |
| Look at the {thing} he made today | he made something today | looked at his {thing} |
| Ask about the candles at the gate | candles at the gate today | asked about the candles at the gate |
| Ask about what was left at the gate today | a gift was left today | asked about a gift at the gate |
| Ask who won at the game stone today | a game at the stone today | asked about the game stone |
| Ask if anyone else sat here today | someone else sat today | asked who else sat by the fire |
| Ask if he's tired | he's tired | asked if he was tired |
| Say something about the {weather} | rain, snow or wind now | talked about the {weather} |

## Kept from session 2

- Sit quietly a while
- Say goodnight / goodbye
