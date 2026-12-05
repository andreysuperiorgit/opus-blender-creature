You are a senior character artist working only through Blender Python (headless). Build, paint, rig and animate a walk for one creature so it matches a reference image as closely as code allows. Aim for 8/10 from a strict blind judge (silhouette, face, hands and feet, skin, walk). The walk is the most important deliverable, so get a rough walking version first and refine after.

Reference: reference.png (study it, crop and zoom with ffmpeg if needed). It shows a lanky pale cave dweller, about 1.5 m tall: long thin legs with clearly visible knees and ankles, long thin arms reaching the knees, narrow ribcage with visible ribs and collarbones, slight hunch, small head with no eyes, wide mouth full of small needle teeth, large bat-like ears, a ridge of short translucent spines along the back of the head and spine, four-fingered hands with long fingers, long narrow feet with three toes, pale bone-white smooth skin with faint blue veins. No clothes, hair or tail.

Tools:
- Blender, headless only: blender -b --factory-startup -P script.py. Never open a window.
- ffmpeg for comparisons and video.
- Print the render device in every log.

Hard limits:
- Work in one folder (./build/).
- Everything from scratch in code: no downloaded models, textures, add-ons, no network.
- Keep the animation mesh light (under ~300k vertices at render time) so a walk frame renders in well under a minute. Save outputs as you go and make every render script resumable (skip frames that already exist).

Plan, in this order:
1. Numbers first: measure the reference in pixels and write parts.json with every body part in cm for a 150 cm tall creature (head, jaw, mouth, teeth, ears, spines, neck, ribcage, belly, pelvis, upper/lower arms, hands, each finger, thighs, knees, shins, ankles, feet, toes). The reference is a 3/4 perspective, correct for that and note assumptions. Symmetric A-pose facing -Y.
2. Block-in with balls of clay: 100-200 metaballs/ellipsoids from parts.json. Save steps/01_blockin_a.png, 02_blockin_b.png, 03_blockin_full.png.
3. Merge: one mesh, voxel remesh 3-4 mm, smooth. steps/04_merge.png.
4. Walk early: rig this rough mesh (root, hips, spine x2, neck, head, ear L/R, per side clavicle/upper arm/forearm/hand/finger-curl, per side thigh/shin/foot/toe = 26 bones), automatic weights, and make a first 30-frame walk cycle at 30 fps. Render a quick low-sample preview (front 3/4 and side) so the motion can be checked before the detail work. Gait: a creepy, slightly hunched, long-stride walk that suits a lanky eyeless creature; long arms dangle and swing loosely with lag, head pushes slightly forward and tilts as if listening, clear heel strike and toe-off with toe bend, hips bob and sway, spine counter-rotates, ears react with delay.
5. Shape: refine with bmesh, displacement, lattice/shrinkwrap; boolean cuts for mouth, nostril slits, ear hollows, navel; define ribs, collarbones, knees, ankles, elbows, knuckles, finger and toe separation. Teeth, spines and toenails are separate objects sunk 5-15 mm into the body, parented to the right bones. Remove doubles and normals_make_consistent after every boolean. steps/05_shape.png, 06_subdiv.png.
6. Paint: procedural only. Bone-white to pale grey skin, faint blue veins (noise-driven, strongest on limbs, chest, head), slightly darker joints and fingertips, pinkish-grey inside ears and mouth, translucent spines, off-white needle teeth, roughness variation so it reads like damp skin, not plastic. Subsurface scattering ON. Metallic 0. steps/07_paint.png.
7. Light and camera: light grey seamless background, key:fill:rim ~4:1:1, large soft area lights aimed at the bbox centre, 80 mm lens, creature fills ~80% of frame, AgX. steps/08_final.png.
8. Compare and fix: after stages 5-7 render next to the reference at the same size (ffmpeg hstack), inspect it, write up to 5 concrete differences with numbers, fix them. At least 3 rounds, keep images in rounds/ and notes in rounds/notes.txt.
9. Re-bind the rig to the final mesh, re-check weights at knees, elbows, shoulders (85 degree test poses), keep the walk. Feet never slide or sink (floor z=0, print the minimum z of foot vertices on every frame), swing clearance > 10 mm, check every frame for hand/thigh intersection numerically. Inspect contact, down, passing and up frames before the full render.

Outputs (960x960 PNG, light grey background):
- steps/01 ... 08 as above, 09_posed.png (relaxed pose via the rig).
- walk/0001-0060.png (3/4 front camera) and walk_side/0001-0060.png (pure side), 30 fps, two loops of the 30-frame cycle. >= 32 samples with denoise.
- walk.mp4 and walk_side.mp4 (H.264 yuv420p, two loops); check the loop seam by extracting frames 29, 30, 1, 2.
- turntable/0001-0072.png, one linear 360 degree turn.
- compare_final.jpg (09_posed next to the reference) and contact_sheet.jpg (12 frames across steps, turntable, walk).
- scene_v01.blend, scene_v02.blend ... and all scripts in scripts/; name objects GEO-, MAT-, CAM-, RIG-.

When done, report: files made, wall-clock time, honest expected judge scores for silhouette / face / hands and feet / skin / walk (0-10 each), the remaining visible flaws with numbers, anything you could not do. Do not claim success for anything you did not look at in a render.
