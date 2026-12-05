# 21-word prompt vs 824-word prompt: Opus 5.5 builds a creature in Blender

Same model (Claude Opus 5.5), same reference image, Blender driven only by Python in headless mode. The only thing that changed was the prompt.

| | first prompt | final prompt |
|---|---|---|
| prompt length | 21 words | 824 words |
| wall-clock time | 44 min | 5 h 21 min |
| tool calls | 35 | 262 |
| tokens processed (mostly cache reads) | 4.7M | 116.6M |
| result | a mannequin | a rigged creature that walks without sliding its feet |

![final vs reference](media/compare_final.jpg)

## What's inside

- `prompts/first_prompt.txt`: the 21-word prompt.
- `prompts/final_prompt.md`: the 824-word prompt. Attach your reference as `reference.png`.
- `final_prompt_build/scripts/`: every script the agent wrote for the final build, in stage order (`s01_blockin.py` ... `s14_pass2_stills.py`) plus helpers (`sdf.py`, `rigwalk.py`, `paint.py`, `common.py`) and shell runners.
- `final_prompt_build/parts.json`: body measurements in cm, taken from the reference before any modelling.
- `final_prompt_build/judge_rounds_notes.txt`: the compare-and-fix rounds (render next to the reference, list differences with numbers, fix).
- `first_prompt_build/scripts/`: the scripts from the 21-word run.
- `media/`: the reference, the final comparison, a contact sheet and both walk cycles.

## What made the difference

1. A reference image and real numbers for every body part (`parts.json`) before modelling.
2. A rough walking version early, detail later.
3. A render after every stage.
4. A blind judge comparing the render to the reference before each fix round. After the final prompt there were 4 short fix rounds of this kind.

## Notes

- Built from scratch in code: no downloaded models, textures or add-ons.
- Local paths were replaced with relative ones. Scripts expect `blender` and `ffmpeg` on your PATH (Blender 5.3).
- Both builds were rendered with the same camera file (`first_prompt_build/cams_v03.json`) so the shots line up in the comparison video.
- Token counts are everything the model processed, almost all of it cache reads.

## Run

```
blender -b --factory-startup -P final_prompt_build/scripts/s01_blockin.py
```

and continue through the numbered stages, or hand `prompts/final_prompt.md` to your own agent with a reference image.

MIT license.
