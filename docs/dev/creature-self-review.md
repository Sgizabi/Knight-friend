# Creature self-review (2026-12-11)

The keeper asked for this: an honest look at the creatures that are already approved. For each one: could I do much
better, where, how, and what would it cost. Each is judged against "go big, extravagant, terrifying"
(feedback-horror-ambition). This is analysis only: nothing has been built from it.
Based on: the code in docs/creatures.js, plus picture tiles of each one at its key moments (preview, 12-11).

## Numbers that drive the review

- At the preview's default view the camera is **6.3 m** from the Measurer's head, which gives **~146 px per metre**
  (45° field of view, 768 px tall).
  Its whole open head is **~44 px**. Each glass instrument (radius 0.5–2 cm) is **2–6 px**, and the 3 cm lens is about 4 px.
  The "one dense detail cluster" from the design is real, but it is drawn at a scale nobody sees.
- **Shared body.** The Measurer, the Annotator and the Between are all built from **5–8-sided tubes of nearly even
  thickness**, with balls at the joints and one flat colour. The Between's limbs are `CylinderGeometry(.78, 1, 1, 6)`.
  That is the "wooden mannequin" look that both the keeper and I noticed.
- **The Between's tendrils.** About 11 visible tendrils, of even width, rising mostly from the head.
  At night, from about 6 m, the space inside them shows as **plain dark purple**: the galaxies don't show.

## Why I held back

I aimed for "it reads cleanly, doesn't clip, and the numbers check out". I did not aim for "this is terrifying".
The details are tasteful and small, the materials are clean, and the acts are polite. None of them has a moment
the viewer would remember afterwards.

## Per creature

| Creature | Much better possible? | Biggest gap | Cost |
|---|---|---|---|
| Between | **Yes, the most** | tendrils + body | ~1 session |
| Body kit (Measurer, Annotator, Between, later Curious) | **Yes** | mannequin tubes | ~1 session, shared |
| Measurer | Yes (head) | flower read, instruments invisible | ~0.5 |
| Annotator | Yes (material) | clean prop book | ~0.5 |
| Celestial Reaper | Yes (acts only) | time-stop + tear can't be seen | ~0.5 |
| Little Star | No | (approved fixes only) | 0 |
| Parent (drover) | No | (live, meets its brief) | 0 |

### The Between
- **Seen:** a white figure of tubes like a stick insect, with a crest of flat purple ribbons that reads as "hair".
  The doorway reads as an orange porthole or coin. Of all six it has the widest gap between the idea and what I built.
- **Bolder:**
  - **Tendrils:** 30–40 of them, of mixed thickness, growing from the whole spine and the arms, not just the head.
    Each gets a bright rim, so it reads as a *hole* onto space. The galaxies get 2–3× bigger and brighter, and visibly
    flow along. Some trail on the ground; some rise out of frame. Against the trees, some should pass for branches
    (this is in the design principles; I didn't use it).
  - **Body:** swollen knuckles and thin shafts between them, skin you can see through at the joints. It hunches and
    rises to full height only to look.
  - **Arrival:** really unfold out of an edge-on sheet: limbs peeling open one at a time.
  - **Doorway:** the approved braided rim, two-handed hold and pull-back are already the bold version. One addition:
    the Owner's lamplight spills through the ring onto the courtyard grass.
  - Plus the approved seed-pod face with crimson eyes.
- **Risk:** the tendrils are simulated on the CPU (point chains), so 3–4× as many costs frame time. Measure it.

### The shared body kit
- One sculpted limb set:
  - tapered segments with knob swellings at the joints, and tendons along them;
  - skin sunken between the bones;
  - designed unevenness (one arm longer, an extra knuckle);
  - ribs showing through gaps in the coat.
- Upgrades three creatures at once, and every later Curious. Best done before the next tall being is mocked up.

### The Measurer
- **Seen:** the opened skull fans out into a red **flower or crown** on a smooth beige face with two dot eyes:
  a wooden doll with a bloom on its head. The arms are skin-coloured sticks.
- **Bolder:**
  - **Head:** the folds open like a **bone cage**, with wet membrane stretched between them, not petals spreading outward.
  - **Instruments:** 3–4× bigger and more of them, *grown through* the bone. They move on their own: rods telescope
    out, the dial needle twitches, the lens turns down into the socket.
  - **One remembered moment:** it bends right down until its open head is level with Rooken's face (no touch),
    and the instruments come out toward him.
- The approved fixes (one-joint-at-a-time arms, deep eye hollows) still stand.

### The Annotator
- **Seen:** the book head reads clearly. Too clearly: a new brown hardback with a stitched seam, like a prop.
  The leaves on the coat read as white confetti. The open pages are plain paper.
- **Bolder:**
  - **Cover:** visibly *hide*: pale, with pores, a healed brand, stitches crusted dark.
  - **Eye holes:** they weep.
  - **Pages:** thin layers of skin that glow faintly against light, with veins in them.
  - **Gutter:** wet red flesh that pulses.
  - **Opening:** strands of tissue stretch between the pages before they part.
  - **Coat leaves:** pages **nailed into its body** through the coat.
  - **Ink:** red drips run down its front as it writes.
- The jaw version can be deleted.

### The Celestial Reaper
- **Seen:** a strong silhouette, and the moon blade reads at once. But from the back or the side it is the most
  familiar shape of all six (a classic reaper), and the time-stop and the tear change nothing you can see in the frame.
- **Bolder:**
  - **Time-stop:** the fire's flames freeze as orange glass, the motes hang in the air, the hare stops mid-leap,
    and the colour drains from everything except its stars.
  - **The tear:** a tall slit behind it where the sky peels back onto *its* sky, with a different moon.

### The Fallen Little Star
- It works: the silhouette, the glow and the stars inside all read, even when small. The keeper already called it
  the cutest. It is not a horror being, so it needs no bolder version. It needs only the approved fixes: the float,
  a path round the well, and no sudden snap in its idle.

### The Parent (drover)
- Live, and it meets its brief ("scary but oddly peaceful"): the bull skull reads strongly. I don't suggest an
  upgrade. If the body kit gets redone, it could take the new kit later.

## Where this goes

Keeper decided 12-11: do it right after the Hand's Owner + Dollhouse Hand mockups, before the Hollow Host and the Long Walk (the Long Walk is built on the new kit). Order: Between → body kit → Measurer head →
Annotator material → Reaper acts. The next mockups (Hand's Owner + Dollhouse Hand, Hollow Host, Long Walk) should be
built to this bar from the start:
- key details sized to be seen from the game's view;
- materials that aren't clean;
- one remembered moment each.
