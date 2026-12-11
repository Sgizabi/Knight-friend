# His eyes: tests (2026-12-11)

- `p01-p12.png`: the 12 portraits from docs/dev/portrait-test/, drawn by headless Chrome (brain/eyes.py).
  `results.json`: gemini-3.5-flash-lite on each, blind and knowing what was meant. Honest, no flattery;
  over-called "floating" heads; two blind replies cut off (thinking took the room).
- `loop-lite/`: the whole loop on the real models (his Groq model draws, flash-lite looks, he chooses):
  3 portraits + 1 drawing. He kept 2, redrew 2. The look said Pip's cap floated when it overlaps the
  head, so his three notebook lines all became "no gaps" (and one carried a NUL).
- Flash vs flash-lite on 3 known pictures: Flash right where lite was wrong, never parroted the
  prompt's examples; same ~1.7k tokens a look. Looks now use gemini-3.5-flash (llm.EYES_MODEL).
- `loop/`: the loop again with Flash and the fixes. Flash's readings match what a person sees
  (Moth = "a guitar pick or map pin", the crow = "a bowtie", Bramble's dog = "a tiny stick figure with
  a large oval head", Pip's face "embedded in the torso"); one over-call left (Bramble's hat). He kept
  all four ("It's funny enough to keep") and wrote no notebook line: his choice.
