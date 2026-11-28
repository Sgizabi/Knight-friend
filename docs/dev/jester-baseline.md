# Jester baseline (2026-11-28, before the hand and foot work)

These are the review checker's numbers (`docs/dev/jester-review.js`) for the jester as committed in 3c1bbd1, friendly
mood. They're kept so that later passes can be compared against them. The checker's tolerances come from section 10
of the book.

## Problems found in nearly every act

- **Feet skate.** The legs are posed joint by joint, so whenever the hips sway, bob or travel, the "planted" feet go
  with them. Even in plain standing, a planted foot drifts 10-16 cm over 45 s. During the sneak, creep, knock, wallsit
  and lean walks, each step slides 30-70 cm, because the body travels while the foot is down. **Fix: foot locking.**
  A planted foot gets a world target, and the leg reaches it, like the hands.
- **Toes sink.** The ball of the foot is 2-3 cm under the ground when standing, because the bounce rises onto the toes
  while the hips stay level. Crouches without leg compensation sink much further: spin wind-up 12 cm, bow 10 cm,
  backflip crouch 13 cm, handstand fold 24 cm. The same foot locking fixes this.
- **Hands go through the body and face.** The chin idle puts its fingers 8 cm into the mask and hood. Peek, tilt,
  who-me, aside, sneak, creep, duck and sulk all have 40-130 clipping pairs. Moving between idles (behind the back to
  loose) sweeps the hands 13 cm through the breeches and thighs. **Fix: the hand system,** which places the palm or
  fingertip rather than the wrist, and moves hands round the body, not through it.
- **Held aims are missed by 2-7 cm** at holds. The IK solves against the chest's pose from before the frame, so it
  lags when the chest moves.

## Act by act (the worst items)

| Act | Worst items |
|---|---|
| spin | toes 12 cm under the ground in the wind-up; feet slide 37-49 cm during the spin (no pivot foot) |
| flip, juggle, jingle, tilt, whome, shrug, aside, bored | standing skate and toe sink only; juggle and shrug are rebuilds anyway |
| bow | toes 10 cm under the ground; R wrist 6 cm off its aim |
| flower | L wrist 7 cm off its aim |
| maskoff | 116 clipping pairs; L wrist 76 cm off its aim (the mask reach isn't recorded properly) |
| cartwheel | fingers 27 cm under the ground (the hands never plant); feet slide 26-84 cm; head and hips pop 6 cm at 0.25 s |
| backflip | crouch sinks the feet 13 cm; in flight, the hand aims don't turn with the body (arms point at a fixed spot in space, 1.3 m off); shoulders flip .65 rad in a frame |
| handstand | the whole body pops 36 cm at 0.97 s; toes 24 cm under the ground in the fold |
| sneak, creep | 106 / 191 clipping pairs; feet slide 54-72 cm per step |
| copy | L wrist 15 cm off its aim |
| wallsit | head, hips and feet pop 20 cm hopping up (3.02 s) and 4 cm at 3.42 s and 25.42 s |
| lounge | getting up: wrists 33-49 cm off their aims |
| lean | feet slide 96 cm walking off the wall |
| sulk | elbow flips .9 rad a frame at 16 s (getting up) |
| spotlight | R wrist 26 cm off its aim |
| cheese | wrists 54-59 cm off their aims (the tripod and camera reaches) |
| fog | R wrist 27 cm off its aim (the pane is out of reach) |
| duck | 125 clipping pairs (hands over the head go into the hood) |
| hide | no pops once the intended confetti pop is excluded |
| comeback | didn't start on the test stage (it needs the camera looking away) |

The first frames of many acts also show **turn snaps** of about .2 rad a frame (12 rad/s), where it swings round to
face its mark without stepping.
