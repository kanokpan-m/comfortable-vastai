# Automatic rigging pipeline for anime and game characters (hair, skirts, loose cloth)

Report date: 2026-11-23, revised the same day after review. Built from a six-angle research sweep plus adversarial verification of the main candidates, then a review pass that re-read the primary pages. Where the sweep and the verification disagree, this report follows the verification.

**Markers used in this report (one rule each):**

- **(U)**: unconfirmed. No source checked in this research says it. Treat it as a guess to test.
- **(inferred)**: my reading of code or docs; the source does not state it in words.
- **(vendor claim)**: only the seller or the authors say it; no independent test found.
- **(older)**: the source is from before 2025.
- **(judgement)**: the report's own opinion, not a sourced fact.

The web-search budget ran out during the revision. New items in this revision were checked by fetching their primary pages directly. The searches still to run are listed in §5 "Open questions".

Short glossary (first use):

- **Armature / skeleton**: the bone hierarchy that moves a mesh.
- **Skin weights**: per-vertex numbers that say how much each bone moves that vertex. Blender stores them as vertex groups. Standard skinning (linear blend skinning, LBS) mixes bone transforms by these weights.
- **Chain**: a row of bones, one after another, for a hair strand, braid or skirt panel.
- **Secondary motion**: movement that follows from the body, such as hair swinging or a skirt draping, not posed directly.
- **Spring bones**: bone chains driven by a simple spring simulation instead of keyframes.
- **Collider**: a sphere, capsule or mesh that simulated bones or cloth must not pass through.
- **Bind pose / rest pose**: the pose the mesh was skinned in.
- **Pre-roll**: simulated frames before the frame you keep, so the simulation can settle.
- **Proxy**: a simple, clean stand-in mesh that is simulated instead of the real one; the real mesh then follows it.
- **J2J**: joint-to-joint distance, a skeleton accuracy metric (lower is better). **Skin L1**: average skin-weight error (lower is better).
- **Voxel**: a small cube in a 3D grid; voxel methods fill the character's volume with them.

---

## 1. Short answer

### For any 3D character

No released tool or model, as of 23 Nov 2026, generates a good armature, good skin weights and hair/skirt secondary motion for any model on its own.

- The one learned method built for skirts and hair, **TailorRig** (arXiv 2611.02902, Nov 2026, accepted to SIGGRAPH Asia 2026), generates garment chains and chain-restricted weights. Its code link returned 404 when checked and its dataset is research-only ([paper](https://arxiv.org/html/2611.02902v2), [abs](https://arxiv.org/abs/2611.02902), [repo 404](https://github.com/Tencent/TailorRig), [dataset](https://huggingface.co/datasets/tencent/TailorRig)).
- The released learned riggers give body skeletons. In practice they drop or mis-weight hair and skirt chains: SkinTokens/TokenRig outputs a fixed 52-joint humanoid and scrambles weights on custom skeletons ([issue #12](https://github.com/VAST-AI-Research/SkinTokens/issues/12), [vroid.yaml](https://raw.githubusercontent.com/VAST-AI-Research/SkinTokens/main/configs/skeleton/vroid.yaml)); UniRig's released weights produce body bones only ([issue #50](https://github.com/VAST-AI-Research/UniRig/issues/50)); Make-It-Animatable's default post-processing forces leg geometry to one leg or the other (inferred) ([app_v2.py](https://github.com/jasongzy/Make-It-Animatable/blob/v2/app_v2.py)).
- Web and template auto-riggers (Mixamo, AccuRIG, Meshy, Mesh2Motion) build mainly body skeletons ([StraySpark 2026](https://www.strayspark.studio/blog/ai-auto-rigging-showdown-2026-tripo-meshy-cascadeur-mixamo), [Mesh2Motion](https://mesh2motion.org)). Meshy's API says its output "might" include extra bones for hair or clothing, with no detail, while its web guide says custom bones such as tail physics must be added by hand in Blender or Maya ([API](https://docs.meshy.ai/api/rigging), [guide](https://docs.meshy.ai/en/webapp/guides/3d-model/rigging)).

So the recommended pipeline is a **hybrid**, mostly inside Blender:

1. **Clean the mesh**: split it into garment objects, then weld split vertices per object (Merge by Distance, very small threshold), delete loose parts, dissolve degenerate faces ([Blender cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html)).
2. **Body skeleton**: Auto-Rig Pro Smart, or keep an existing skeleton ([ARP docs](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html)). A learned option for a template-like body only: SkinTokens on a rented GPU with 14 GB or more ([README](https://raw.githubusercontent.com/VAST-AI-Research/SkinTokens/main/README.md)).
3. **Secondary chains, semi-automatic**: SwayRig (skirt rings, hair strands) ([docs](https://superhivemarket.com/products/swayrig/docs)), Auto-Rig Pro Kilt and Spline IK limbs ([ARP docs](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html)), Hair Bone Generator ([extension](https://extensions.blender.org/add-ons/hair-bone-generator/)), CC Blender Tools "Bones from Cards" ([docs](https://soupday.github.io/cc_blender_tools/spring-bones.html)). Skip skirt and sleeve chains if you take the cloth route in step 6.
4. **Weights**: voxel binding for body plus clothes (Adaptive Auto Skinning or Voxel Heat Diffuse Skinning), then bind each skirt or hair part only to its own chains plus its parent bone ([AAS FAQ](https://jessyleite.dev/posts/autoskin-faq/), [VHDS](https://superhivemarket.com/products/voxel-heat-diffuse-skinning)).
5. **Smooth deformation**: Bendy Bones on chains, Corrective Smooth after the Armature modifier ([B-Bones](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html), [Corrective Smooth](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/corrective_smooth.html)).
6. **Secondary motion for still renders**: simulate, do not hand-pose. Use **one cloth proxy per garment** (both skirt panels in one object, self-collision on), pinned at the waist, with body collision, played from the bind pose into the target pose; the render mesh follows the proxy through Surface Deform ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html), [Surface Deform](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html)). Hair: simulate a few guide chains **with side links** (or a smooth hair shell) and let the cards follow them with blended weights, not one independent spring chain per card ([Easy Rigid Body](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [SwayRig](https://superhivemarket.com/products/swayrig/docs)).
7. **Poses**: retarget body motion from licence-clean sources; leave hair and skirt to physics ([RetargetKit](https://superhivemarket.com/products/retargetkit/docs)).
8. **Fallback for poses where cloth still fails**: generate those views from a few clean renders with your image-edit and camera-angle workflows, accepting a risk of off-model drift (Step 8).

Learned riggers are worth watching, not depending on. **Next check: on or after 2027-01-05**, see whether the TailorRig repo is live, that it ships model weights (not only code), and under what licence ([repo](https://github.com/Tencent/TailorRig)).

### For the Yue model (a game rip that already has a Bip001 skeleton)

Do not re-rig from scratch, and do not run an AI rigger on it.

- **Keep the Bip001 body bones.** If the rip still carries the game's own skin weights, those are probably better than any auto-weights for the original bones (judgement, unconfirmed). Check the vertex groups before anything else.
- **Check the existing 5-bone skirt chains first.** They are probably the game's own secondary bones with their original weights (inferred). Test them on small, near-rest poses; replace them only for the large poses that kink (Step 2).
- **Split, then weld per object** (on a copy). Heat weights, smoothing, inpainting and cloth all stop at seams on an unwelded mesh. Blender stores UVs per face corner, so welding positions keeps the UV layout ([cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html), [weight paint](https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html)). Render the welded copy; do not copy results back to the unwelded original (Step 0).
- **Skirt panels and wide sleeves, for stills**: drop the 5-bone pose-and-settle approach for large poses. Simulate one clean proxy per garment (front and back skirt panels in **one** object, sewn at the side seams if they meet, self-collision on) and drive the real panels from it with Surface Deform. Pin the waistband, make the body (or capsule proxies on the legs) a collider, animate from bind pose into the target pose, and apply at the settled frame ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html), [Surface Deform](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html), [shape settings](https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html)).
- **Bone route for the skirt (if you need bones)**: a ring of more chains across both panels (SwayRig Skirt mode, default 8 chains, 1-10 bones each) or an Auto-Rig Pro Kilt limb with leg collision, plus side links and leg capsules (Easy Rigid Body, needs Blender 5.2.2+) ([SwayRig](https://superhivemarket.com/products/swayrig/docs), [ARP](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html), [Easy Rigid Body](https://superhivemarket.com/products/easy-rigid-body-onion365/docs)).
- **Hair and braid**: independent spring chains are what made the hair spiky. Simulate a few guide chains with side links, then give each card weights blended across neighbouring guide chains (or drive the cards from a smooth simulated shell with Surface Deform). Use Bendy Bones for smooth bend and twist, and colliders on head, neck and shoulders ([Easy Rigid Body](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [SwayRig](https://superhivemarket.com/products/swayrig/docs), [B-Bones](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html)).
- **Poses**: RetargetKit is the only retargeter found that lists 3ds Max Biped, but whether it recognises the "Bip001" prefix is unconfirmed: test it in Step 5 ([docs](https://superhivemarket.com/products/retargetkit/docs)). toyxyz RGB MoCap exports Biped-layout BVH from video and runs locally ([repo](https://github.com/toyxyz/toyxyz_RGBMocap)); CMU mocap is free to use ([FAQ](https://mocap.cs.cmu.edu/faqs.php)).
- **Not for Yue**: SkinTokens `--use_skeleton`. A user reported that a 113-joint biped with twist and scapula bones got scrambled weights, with the head moving the skirt ([#12](https://github.com/VAST-AI-Research/SkinTokens/issues/12)). That is exactly the Bip001-with-twist-bones case.

---

## 2. Why auto-rigging fails on long hair, skirts and loose cloth

### The causes

1. **Fixed body templates.** Mixamo, Make-It-Animatable, AccuRIG, Meshy and the Tencent/Hunyuan template rigger build a humanoid body skeleton with no dedicated hair, skirt or sleeve bones ([MIA paper](https://arxiv.org/html/2411.18197v2), [AccuRIG feedback](https://www.reallusion.com/FeedBackTracker/Issue/CC5-Please-allow-us-to-add-bones-to-the-accuRIG), [Meshy guide](https://docs.meshy.ai/en/webapp/guides/3d-model/rigging), [Hunyuan3D Studio](https://arxiv.org/html/2509.12815v1)). Cloth then has to take weights from the nearest body bone. A long skirt is read as legs ([Adobe forum](https://community.adobe.com/questions-696/mixamo-rigging-not-rig-properly-589430)), and long hair is glued to head, neck or spine.

2. **Proximity and visibility weighting.** Blender's automatic weights (bone heat, 2007 algorithm, older) inject heat at vertices each bone can "see" and diffuse it over the surface ([Blender manual](https://docs.blender.org/manual/en/latest/animation/armatures/skinning/parenting.html)). Closest-point weight transfer copies the nearest body weight. Both give a skirt thigh weights, so the skirt splits down the middle. Epic's weight-inpainting paper (2023, older) shows the closest-point baseline splitting a dress and binding one flared trouser leg to the other leg ([preprint](https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/preprint.pdf)). Research on SMPL body-weight transfer reports the same discontinuities on skirts ([SkiRT](https://is.mpg.de/uploads/publication_attachment/attachment/695/SkiRT_main_paper.pdf), [FreeCloth](https://arxiv.org/html/2411.19942v2)).

3. **Disconnected or seam-split geometry.** Heat diffusion stays inside each connected piece. If any piece has no vertex visible to a bone, the whole solve can fail ("failed to find solution") ([issue #45493](https://projects.blender.org/blender/blender/issues/45493)). Zero-area or long thin triangles and tiny scale also break it ([developer note, older](https://archive.blender.org/lists/bf-committers/2013-September/041737.html), [#84609](https://projects.blender.org/blender/blender/issues/84609)). Weight Smooth and Corrective Smooth only work across connected edges ([weight paint](https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html)). Weight inpainting assumes connected garments ([preprint](https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/preprint.pdf)). Learned riggers (UniRig, Puppeteer) bleed weights onto unconnected parts ([SkinTokens Fig. 7](https://arxiv.org/html/2602.04805)). A mesh split at every UV seam is the worst case for all of these.

4. **Thin single-sided parts.** Hair cards and single-layer skirt panels have no interior. Learned riggers sample a point cloud: RigAnything uses 1,024 points for the whole mesh ([config](https://huggingface.co/Isabellaliu/RigAnything/raw/main/config.yaml)); MagicArticulate and Puppeteer remesh with marching cubes first ([MagicArticulate paper](https://arxiv.org/html/2502.12135v2), [Puppeteer demo](https://github.com/Seed3D/Puppeteer/blob/main/skeleton/demo.py)). Voxel methods need volume: Adaptive Auto Skinning's developer warns that thin double-sided cloth with no interior still needs care ([FAQ](https://jessyleite.dev/posts/autoskin-faq/)); Maya's Geodesic Voxel Binding needs joints inside the mesh ([Autodesk](https://help.autodesk.com/cloudhelp/2022/ENU/Maya-CharacterAnimation/files/GUID-5EFDB81B-E332-4D6C-B1BB-0B989AD2F2C7.htm)).

5. **Joint caps.** RigAnything allows 64 joints, and its authors dropped training shapes above 64, often hair and face rigs ([paper](https://arxiv.org/html/2502.09615v2)). Puppeteer's skinning silently skips skeletons above 70 joints ([main.py](https://github.com/Seed3D/Puppeteer/blob/main/skinning/main.py)). A body plus dense hair and skirt chains easily exceeds both.

6. **Chains with no side links.** Spring-bone chains are simulated one by one. Nothing ties neighbouring skirt chains or hair chains together, so a leg can pass between them and neighbouring hair cards drift apart ([VRChat PhysBones](https://creators.vrchat.com/common-components/physbones), [Roblox SmartBone thread, 2023, older](https://devforum.roblox.com/t/smartbone-2-simulated-physics-and-collision-solution-for-bones/2728928?page=4)). This is also what the user's home-made verlet settle lacked.

7. **Too few bones and no twist.** Five bones per wide panel bend in five straight segments and cannot twist smoothly. Bendy Bones interpolate bend and roll along a curve between joints ([manual](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html)).

### What actually fixes it

| Problem | Fix | Source |
|---|---|---|
| Cloth weighted to legs or body | Give each garment its own chains; bind each part only to its chains plus its parent (pelvis or head). Tools: Blender "Assign Automatic from Bones", ARP "Selected Bones Only", VHDS "Use Selected Bones", AAS "Only Selected", or set leg bones to non-deform during the bind | [Blender](https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html), [ARP](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html), [VHDS](https://superhivemarket.com/products/voxel-heat-diffuse-skinning), [AAS](https://superhivemarket.com/products/adaptive-auto-skinning) |
| Seam-split mesh | Merge by Distance with a very small threshold before weighting or simulating; check UV islands afterwards (large thresholds can merge coincident UVs) | [cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html), [T84419](https://developer.blender.org/T84419), [#78916](https://projects.blender.org/blender/blender/issues/78916) |
| Separate pieces and layered clothes | Voxel binding treats all pieces as one solid | [VHDS](https://superhivemarket.com/products/voxel-heat-diffuse-skinning), [Autodesk geomBind](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Commands/geomBind.html) |
| Skirt between the legs | Cloth simulation with body collision (cloth has side connectivity); or chain physics with side links and leg capsules | [cloth](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html), [Easy Rigid Body](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [KawaiiPhysics skirt guide](https://github.com/pafuhana1213/KawaiiPhysics/wiki/Tutorial-Skirt-en), [Magica Cloth 2](https://magicasoft.jp/en/mc2_bonecloth_mesh/) |
| Spiky hair (cards diverge) | Simulate a few linked guide chains or a smooth shell; cards follow with weights blended across neighbouring chains | [Easy Rigid Body](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [SwayRig](https://superhivemarket.com/products/swayrig/docs) |
| Kinks and twist | More bones per chain, Bendy Bones, Corrective Smooth | [B-Bones](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html), [Corrective Smooth](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/corrective_smooth.html) |
| Garment-aware learned rigging | Assign each vertex to a chain first, then refine weights inside it (TailorRig). Not released | [TailorRig](https://arxiv.org/html/2611.02902v2) |

---

## 3. Comparison tables

Hardware notes: "3050 Ti" = local 4 GB laptop; "5090/PRO 6000" = rented Blackwell cards (sm_120), which need CUDA 12.8+ builds ([PyTorch forum](https://discuss.pytorch.org/t/nvidia-geforce-rtx-5090-with-cuda-capability-sm-120-is-not-compatible-with-the-current-pytorch-installation/216518)). Caveats that change what you do (minimum Blender version, Biped recognition, security) are repeated in the matching step of §4.

### 3.1 Learned riggers (models and papers)

| Name (year) | What it outputs | Hair / skirt handling | Code / licence | Hardware | Blender fit | Verdict |
|---|---|---|---|---|---|---|
| **TailorRig** (Nov 2026, SIGGRAPH Asia 2026) [paper](https://arxiv.org/html/2611.02902v2), [abs](https://arxiv.org/abs/2611.02902) | Body skeleton plus auxiliary chains for skirts, capes, long hair, ribbons, sleeves; hierarchical skin weights | Built for it. Auxiliary J2J 0.068 vs UniRig 0.191 / Puppeteer 0.201; artist score 4.56 vs 3.37 / 2.98; estimated repair time 0.80 h vs UniRig 1.38 / Puppeteer 2.70 / Pinocchio 3.48 h (expert estimates, not timed edits). Needs a humanoid body template; semantic labels optional; chains made "only when desired" | Code repo 404 ([link](https://github.com/Tencent/TailorRig)); dataset research-only ([HF](https://huggingface.co/datasets/tencent/TailorRig)) | Not stated | None yet | Best idea, not usable. Watch for release |
| **SkinTokens / TokenRig** (Feb 2026, v2 Oct 2026) [paper](https://arxiv.org/html/2602.04805v2) | Skeleton plus skin weights, or weights for your skeleton (`--use_skeleton`) | Paper shows anime characters and says RL adds accessory bones (qualitative). Released model in auto mode gives a fixed 52-joint humanoid and drops costume chains; a 113-joint biped with twist and scapula bones got scrambled weights, head moving the skirt ([#12](https://github.com/VAST-AI-Research/SkinTokens/issues/12), user report 28 Sep 2026, no maintainer reply) | MIT, but a `michelangelo` subfolder is GPL ([#9](https://github.com/VAST-AI-Research/SkinTokens/issues/9)); weights ~1.6 GB ([HF](https://huggingface.co/VAST-AI/SkinTokens)) | NVIDIA ≥14 GB, PyTorch 2.7, flash-attn; not on 3050 Ti. Free ZeroGPU Space exists ([Space](https://huggingface.co/spaces/VAST-AI/SkinTokens)). Windows not documented. Blackwell support (U) | GLB import; delete `glTF_not_exported` node; bone-tail bug ([#8](https://github.com/VAST-AI-Research/SkinTokens/issues/8)); bpy server exposes remote code execution ([#16](https://github.com/VAST-AI-Research/SkinTokens/issues/16)) | Best on its authors' benchmarks (same lab as UniRig); no independent test. Body only. Not for Bip001 with twist bones |
| **UniRig** (2025, TOG 44(4)) [paper](https://arxiv.org/html/2504.12451) | Skeleton plus skin weights | Paper has spring-bone tokens and VRoid training; release has only Articulation-XL weights; spring bones "still in progress" ([#46](https://github.com/VAST-AI-Research/UniRig/issues/46)); humans get body bones only ([#50](https://github.com/VAST-AI-Research/UniRig/issues/50)); garment-body coupling in TailorRig Fig. 9 | MIT ([repo](https://github.com/VAST-AI-Research/UniRig)) | ≥8 GB; Windows not supported; Blackwell PR unmerged ([search](https://api.github.com/search/issues?q=repo:VAST-AI-Research/UniRig+windows)) | FBX/GLB; ComfyUI wrapper (GPL-3.0) ([repo](https://github.com/PozzettiAndrea/ComfyUI-UniRig)) | Beaten by SkinTokens on the SkinTokens authors' (same lab) benchmarks only. Skip |
| **Puppeteer** (NeurIPS 2025) [paper](https://arxiv.org/html/2508.10898v1) | Skeleton plus skin weights; optional video-driven animation | Authors say flowing hair and fluttering cloth are not captured. Skinning skips >70 joints. Bleeds onto unconnected parts ([SkinTokens](https://arxiv.org/html/2602.04805)) | Apache-2.0 repo, but skinning needs PartField (NVIDIA non-commercial) and Michelangelo (GPL-3.0) ([.gitmodules](https://github.com/Seed3D/Puppeteer/blob/main/.gitmodules), [PartField licence](https://github.com/nv-tlabs/PartField/blob/main/LICENSE)) | 4.6 GB skeleton / 4.2 GB skin ([skeleton README](https://github.com/Seed3D/Puppeteer/blob/main/skeleton/README.md)); pinned CUDA 11.8, no Blackwell | FBX export drops UVs and materials ([#17](https://github.com/Seed3D/Puppeteer/issues/17)) | Weak for hair and skirts. Skip |
| **MagicArticulate** (CVPR 2025) [README](https://raw.githubusercontent.com/Seed3D/MagicArticulate/main/README.md) | Skeleton only (skinning never released, [#19](https://github.com/Seed3D/MagicArticulate/issues/19)) | No hair or skirt handling; auxiliary J2J 0.202 in TailorRig | Apache-2.0 plus GPL Michelangelo; possible non-commercial MeshAnything code ([#31](https://github.com/Seed3D/MagicArticulate/issues/31), U) | 4.6 GB; flash-attn fails on Windows ([#15](https://github.com/Seed3D/MagicArticulate/issues/15)) | No armature importer ([#17](https://github.com/Seed3D/MagicArticulate/issues/17)) | Obsolete. Skip |
| **Make-It-Animatable v1/v2** (CVPR 2025; v2 Sep 2026) [paper](https://arxiv.org/html/2411.18197v2) | Fixed 52-bone Mixamo-style skeleton, weights, rest-pose transform | No hair/skirt bones. v2 post-processing makes left and right leg chains mutually exclusive, so a long skirt is pushed to one leg (inferred) ([app_v2.py](https://github.com/jasongzy/Make-It-Animatable/blob/v2/app_v2.py)) | Code MIT ([LICENSE](https://github.com/jasongzy/Make-It-Animatable/blob/main/LICENSE)), weights Apache-2.0; v2 inherits Hunyuan3D 2.1 licence (excludes EU, UK, South Korea) ([licence](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE)) | Linux only; Windows issue open ([#15](https://github.com/jasongzy/Make-It-Animatable/issues/15)); VRAM not stated | FBX import | Same failure as Mixamo. Skip |
| **RigAnything** (TOG 2025) [paper](https://arxiv.org/html/2502.09615v2) | ≤64 unnamed joints plus weights (GLB) | 64-joint cap; 1,024 sample points; poor weights on disconnected meshes ([#3](https://github.com/Isabella98Liu/RigAnything/issues/3)) | Adobe Research License: non-commercial academic only ([LICENSE](https://github.com/Isabella98Liu/RigAnything/blob/main/LICENSE.md)) | VRAM not stated; bash/Linux | GLB; wipes existing armature | Skip |
| **DRiVE** (CVPR 2025) [paper](https://arxiv.org/html/2411.17423) | Skeleton with hair and skirt joints, skinning, on generated 3D Gaussians | Built for anime hair/skirt joints (AnimeRig, 9,420 VRoid models) | Partial code ([repo](https://github.com/yisuanwang/DRiVE)); licence (U); paper CC BY-NC-SA | Not reported | Rigging an existing mesh not documented (U) | Not for a game rip |
| **ViP-Rig** (Jul 2026, v2 Oct 2026) [abs](https://arxiv.org/abs/2607.27982), [paper](https://arxiv.org/html/2607.27982) | Sketch-guided skeleton and weights (adapters on UniRig/Puppeteer); evaluated on Articulation-XL2.0 and ModelsResource | Not hair/skirt specific, but sketch-controlled skeletons are the one released-paper route to adding chains by hand-drawn prompts | No code linked on the abs page | — | — | Not usable yet |
| **Animator-centric skeleton generation** (CVPR 2026) [abs](https://arxiv.org/abs/2604.20539) | Skeleton, with a semantic bone-category tokenizer and a "learnable density interval module" for soft control of bone density; 82,633-mesh dataset | Hair and skirt handling not stated | No code link on the abs page | Not stated | — | Not usable |
| ARMO, Auto-Connect, Anymate, HumanRig | Skeleton (± weights) | Not addressed (HumanRig: Mixamo skeleton) | ARMO "coming soon" ([page](https://armo-omnirig.github.io)); Auto-Connect no code ([abs](https://arxiv.org/abs/2506.11430)); Anymate no licence ([README](https://raw.githubusercontent.com/yfde/Anymate/main/README.md)); HumanRig dataset only ([repo](https://github.com/c8241998/HumanRig)) | — | — | Research only |
| Rigel3D, AniGen (2026) | New mesh plus rig from an image | Not discussed | No code (U) ([Rigel3D](https://arxiv.org/html/2605.13129), [AniGen](https://arxiv.org/abs/2604.08746)) | — | Does not rig your mesh | Not applicable |
| RigNet + brignet (2020, older) | Skeleton plus weights | None; far behind all 2025-26 methods | GPL-3.0 ([RigNet](https://github.com/zhan-xu/RigNet), [brignet](https://github.com/pKrime/brignet)) | Local GPU | Blender add-on | Obsolete |

### 3.2 Rigging tools and services

| Name | What it outputs | Hair / skirt handling | Code / licence | Hardware | Blender fit | Verdict |
|---|---|---|---|---|---|---|
| **Auto-Rig Pro** 3.79.23 (20 Nov 2026) [store](https://superhivemarket.com/products/auto-rig-pro) | Body rig (Smart, AI markers for symmetrical humanoids), manual limbs, 4 bind engines, Remap retargeting | **Kilt** limb for skirts with constrained leg collision (best on loose cloth, can clip, "never as nice" as simulation); Spline IK with twist controller; Bendy-Bone chains for hair (not FBX-exportable). No physics ([docs](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html)) | Commercial: $25 Lite / $50 Full; listed GPL with "multiple licenses" (U) | CPU | Native, Blender 2.93-5.3 ([versions](https://superhivemarket.com/products/auto-rig-pro/versions)) | Best body-rig and chain-building tool. Quick Rig has no Biped preset ([Quick Rig](https://superhivemarket.com/products/auto-rig-pro-quick-rig)) |
| **SwayRig** 1.0.0 (~Nov 2026) [docs](https://superhivemarket.com/products/swayrig/docs) | Skirt, hair and "Tail, Ribbon, Ears" chains plus smooth weights on an existing armature, for the VRChat/Unity workflow | Skirt: chains around the skirt from waist to hem, default 8 chains x 3 bones (3-32 chains, 1-10 bones), root on the hips. Hair: "strands that hang together share a chain", up to 12 by default; a connected mass gets one chain unless separated first. Tail, Ribbon, Ears: default up to 8 chains, 4 bones in the longest; pieces under 3 cm stay on the parent. Weights blend between neighbouring chains, max 4 bones per vertex. No physics in Blender (2 s "Test Sway" only); adds no PhysBone or leg colliders (done in Unity). Hips found by name (VRoid, VRM, Unity humanoid, Cats, Mixamo); Bip001 not listed, pick the parent by hand | $15, GPL-3.0-or-later | CPU | Blender 4.2-5.2 | Worth testing. Zero reviews (vendor claim) |
| **Hair Bone Generator** 1.2.0 (22 Sep 2026) [extension](https://extensions.blender.org/add-ons/hair-bone-generator/), [80.lv](https://80.lv/articles/this-free-blender-tool-makes-hair-rigging-easier) | Deform bone chain along each hair strand | Hair cards, tubes; weights not mentioned on the extension page | Free, GPL-3.0-or-later | CPU | Blender 4.5 LTS+ | Useful for denser hair chains |
| **Hair Auto Rig V2** (Jun 2026) [BOOTH](https://booth.pm/en/items/8575041) | One chain per hair-card island plus weights plus VRM spring data | Hair cards only | Free; licence not stated | CPU | Blender 4.0+, Blender 5 untested | Island detection may break on seam-split hair (U) |
| **GroomForge Pro** (~Apr 2026) [store](https://superhivemarket.com/products/groomforge) | Bone hierarchy from **guide curves** (not from cards); hair-card generation with baked textures; Alembic / "Send to Unreal" export | Hair only; skin weights not mentioned | $25 Individual, GPL | Windows x64, Apple Silicon | Blender 4.5-5.2 | Option for the "denser chains from curves" route; does not rig existing cards |
| **CC Blender Tools** (soupday) [docs](https://soupday.github.io/cc_blender_tools/spring-bones.html) | "Bones from Cards", "Bind Hair" weights, rigid-body spring sim | Hair cards only; spring docs are 2021-22 (older) | Free on GitHub; licence (U) ([releases](https://github.com/soupday/cc_blender_tools/releases)) | CPU | Blender 5.0 update exists; 5.2 (U); non-CC armatures (U) | Try for hair chains |
| **Mixamo** [StraySpark](https://www.strayspark.studio/blog/ai-auto-rigging-showdown-2026-tripo-meshy-cascadeur-mixamo) | Fixed humanoid skeleton plus weights | None; long outfits read as legs, hair blocks markers ([forum](https://community.adobe.com/questions-696/another-please-place-all-markers-on-the-character-problem-589297)) | Closed, free; unreliable since June 2025 ([forum](https://community.adobe.com/questions-696/mixamo-is-not-end-of-life-it-s-broken-and-fixable-589870)) | Cloud | FBX; official add-on broken on 5.x ([forum](https://community.adobe.com/questions-696/mixamo-add-on-does-not-work-in-5-0-1614894)) | Rejected (correctly) |
| **Mesh2Motion** [repo](https://github.com/scottpetrovic/mesh2motion-app), [site](https://mesh2motion.org) | Template skeletons (humans and many animal types) placed on your model, plus animations; GLB/GLTF only | No hair, skirt or clothing handling documented; skin-weight method not documented | Code MIT, assets CC0; runs in the browser or locally (npm or Docker) | Browser / local | GLB round trip | Free local Mixamo alternative. Body only. Running it locally avoids uploading the rip |
| **AccuRIG 2** 2.1.1 (Sep 2026) [version history](https://actorcore.reallusion.com/static/includes/template/accurig-auto-setup-version-history.html) | CC-style body skeleton with twist bones plus weights | No hair/skirt bones; cannot add bones in free version; replaces existing skeleton ([feedback](https://www.reallusion.com/FeedBackTracker/Issue/Accurig-screws-up-bones-in-imported-Unreal-skeleton)) | Closed freeware; EULA (U) | Windows desktop | FBX/USD | Clean body weights on plain humanoids only |
| **Character Creator 5 + Advanced AccuRIG** [page](https://www.reallusion.com/Character-Creator/auto-rig.html) | Rig, spring-bone hair, PhysX cloth | Skirts weak: long dresses "act like pants" with transfer ([forum](https://forum.reallusion.com/PrintTopic525434.aspx)); fix is cloth physics | Commercial | Windows | Via CC Blender Tools | Not worth it for one rip |
| **Meshy** rigging [API](https://docs.meshy.ai/api/rigging), [guide](https://docs.meshy.ai/en/webapp/guides/3d-model/rigging) | Humanoid/quadruped skeleton (9 templates incl. `max_biped`) plus weights | API: output "might" include extra bones for hair or clothing, no detail. Guide: custom bones such as tail physics must be rigged by hand elsewhere; for best results a T or A pose "with a clear gap between the limbs and the body". API input: textured biped or quadruped, facing +Z, GLB, ≤380k triangles | Closed; free-plan outputs CC BY 4.0 ([pricing](https://docs.meshy.ai/en/webapp/pricing)) | Cloud | FBX/GLB | Body baseline only. `max_biped` is the only cloud template found that matches Bip001, but uploading a rip has IP issues |
| **Tripo** rig v3.0 [docs](https://developers.tripo3d.com/en/models/rig) | Skeleton plus weights | Not documented (U) | Closed, credits | Cloud | GLB/FBX | Untested on skirts |
| Tencent HY rigging API, Hyper3D Rodin rigging, Anything World [Tencent](https://www.tencentcloud.com/document/api/1284/79641), [fal](https://fal.ai/models/hyper3d/rigging/llms.txt), [CG Channel](https://www.cgchannel.com/?p=150924) | Skeleton plus weights | None documented (Rodin "custom" hierarchy untested, U) | Closed | Cloud | FBX/GLB | Skip |
| **Houdini KineFX / APEX + Vellum** (Houdini 22.0 docs) [KineFX](https://www.sidefx.com/docs/houdini/character/kinefx/index.html), [capture](https://www.sidefx.com/docs/houdini/character/kinefx/capture.html), [Autorig Builder](https://www.sidefx.com/docs/houdini/character/kinefx/autorigbuilder.html), [Vellum](https://www.sidefx.com/docs/houdini/vellum/index.html) | Automatic capture weights (Biharmonic, Proximity), rig components applied to an **existing** skeleton (Biped templates, FK chains); Vellum cloth and hair simulation | Autorig Builder does not generate a skeleton from a mesh and has no hair, skirt or dynamics component; capture docs do not mention cloth or hair; Vellum covers cloth and hair (PBD) | Commercial (licence cost not checked, U) | CPU/GPU | FBX/Alembic round trip | Excluded: new software, licence cost and a round trip, with no automatic chain generation |
| **Cascadeur** 2026.2 [help](https://cascadeur.com/help/quick_rigging_tool) | Animation on an existing rig; AutoPosing | Not a mesh auto-rigger; no hair/skirt simulation found | Commercial; free tier non-commercial, no FBX | Desktop | FBX round trip | Pose tool only |
| **Rigify / CloudRig** (built in) [Rigify skin](https://docs.blender.org/manual/de/dev/addons/rigify/rig_types/skin.html), [CloudRig](https://studio.blender.org/training/blender-studio-rigging-tools/cloudrig-rig-type-cloud_chain/) | Rigs from hand-placed meta-rig; B-Bone chain rigs | You place every chain | GPL, free | CPU | Native | Free alternative to ARP |
| **Unreal: Skeletal Editor, Kawaii Physics, Chaos Cloth** [UE 5.8](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes), [Kawaii](https://pafuhana1213.github.io/KawaiiPhysics-Portal/en/) | Manual bones/weights; runtime physics | Good skirt/hair physics once chains exist | Epic licence; Kawaii free | GPU | FBX round trip, physics stays in UE | Reference only |

### 3.3 Skin-weight methods

| Name | What it outputs | Hair / skirt handling | Code / licence | Hardware | Blender fit | Verdict |
|---|---|---|---|---|---|---|
| **Blender automatic weights (bone heat)** (2007 algorithm, older) [manual](https://docs.blender.org/manual/en/latest/animation/armatures/skinning/parenting.html) | Weights for an existing skeleton | Splits skirts between legs; spiky hair-card weights; fails on islands, thin triangles, tiny scale ([#45493](https://projects.blender.org/blender/blender/issues/45493)) | GPL | CPU | Native; "Assign Automatic from Bones" for a bone subset | Use only per part, on a welded mesh |
| **Adaptive Auto Skinning** 1.5.7 (Nov 2026) [store](https://superhivemarket.com/products/adaptive-auto-skinning) | Voxel GPU weights, body and clothes in one pass | Clothing yes; hair/skirts not documented; warns about thin open cloth ([FAQ](https://jessyleite.dev/posts/autoskin-faq/)) | $35 (sale $29.75), GPL | Any DX/Vulkan/Metal GPU or CPU mode; 4 GB fit (U) | Blender 4.2-5.3; reads FBX joint rigs since 1.5.0; ARP bind engine | Good body weighting step. Benchmark 80.9% dominant-bone match on Mixamo/RigNet sets, not anime (vendor claim) |
| **Voxel Heat Diffuse Skinning** 5.1.1 (Oct 2026) [store](https://superhivemarket.com/products/voxel-heat-diffuse-skinning) | Voxel heat weights; Iterative Bone Heat; Auto Fusion | Separate pieces fine; high resolution can break clothes/hair into pieces ([FAQ](https://superhivemarket.com/products/voxel-heat-diffuse-skinning/faq)); no skirt/hair docs; "Use Selected Bones" | $30 Indie; Python GPL, solver binary not GPL | CPU, 8 GB RAM | Blender 3.6-5.3 | Good alternative to AAS. Auto Fusion presets only for Rigify/ARP |
| **ARP bind engines** [docs](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html) | Heat Maps, Voxelized, VHDS, AAS | Selected Bones Only for cloth; Split Parts for pieces; Voxelized for layered clothes | Commercial | CPU | Native | Good if you own ARP. Bind on non-ARP armatures (U) |
| **Geodesic Voxel Binding** (Maya, 2013, older) [geomBind](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Commands/geomBind.html) | Weights | Handles multi-component meshes; joints must be inside mesh; coarse grids merge nearby parts (skirt-leg bleed likely, U) | Closed, Maya subscription | GPU; not in headless Maya | FBX round trip | Not worth a Maya licence |
| **Robust weight transfer (inpainting)** (Epic, 2023, older) [preprint](https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/preprint.pdf) | Weights copied from a skinned body to a garment, unmatched areas inpainted | Fixes dress split and flared trousers; assumes connected garment; gives body weights only (no own chains); fails on very loose garments per SkinCells ([paper](https://arxiv.org/html/2506.14714v2)) | Reference code MIT, open bugs ([#3](https://github.com/rin-23/RobustSkinWeightsTransferCode/issues/3), [#4](https://github.com/rin-23/RobustSkinWeightsTransferCode/issues/4)) | CPU | Sent From Space add-on, documented for Blender 2.9-4.1; 5.2 (U) ([Jinxxy](https://jinxxy.com/SentFromSpaceVR/robust-weight-transfer), [repo](https://github.com/sentfromspacevr/robust-weight-transfer)) | Useful for sleeves and waist area; weld first |
| **Blender Data Transfer** [manual](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html) | Weights by nearest/projected/topology mapping | Closest-point: splits skirts. Topology mapping matches by index and needs "the same number of elements ... ordered in the same way", so it fails after welding | GPL | CPU | Native | Use Nearest Vertex only for small fixes; not for copying welded results back to the seam-split original |
| **SkinTokens `--use_skeleton`** [README](https://raw.githubusercontent.com/VAST-AI-Research/SkinTokens/main/README.md) | Weights for a supplied skeleton | Broken for non-template skeletons per [#12](https://github.com/VAST-AI-Research/SkinTokens/issues/12) (twist-bone biped) | MIT (+GPL part) | ≥14 GB GPU | GLB | Only for a template-like body. Not for Bip001 |
| SkinCells (2026), Robust Biharmonic Skinning (TOG 2025) [SkinCells](https://arxiv.org/html/2506.14714v2), [RBS](https://arxiv.org/html/2406.00238v2) | Optimised weights | SkinCells tested 5 skirts, still notes middle splits; RBS works on triangle soups, cloth untested | No code found (U) | GPU | None | Research only |
| WeightForge Pro, SmartWeight [WeightForge](https://superhivemarket.com/products/weight-forge-pro-voxel-skinning-clothing-weight-transfer), [SmartWeight](https://superhivemarket.com/products/smartweight-smarter-skin-weights/docs) | Weights / transfer | Not documented | Commercial | CPU | Blender 4.2-5.2 | Vendor claim |
| Maya seam averaging (maya-fake-tools) [docs](https://mitsuaki0321.github.io/maya-fake-tools/en/rig/robust_weight_transfer.html) | Weights with "Average Seam Weights" | Fixes seam cracks on split meshes | Open source (licence U) | Maya | Idea only; script it in Blender | Copy the idea |

### 3.4 Secondary-motion methods

| Name | What it outputs | Hair / skirt handling | Code / licence | Hardware | Blender fit | Verdict |
|---|---|---|---|---|---|---|
| **Cloth modifier, pinned, pre-rolled, applied** [introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html), [shape](https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html), [examples](https://docs.blender.org/manual/en/dev/physics/cloth/examples.html) | Deformed mesh; apply to freeze a still | Best for skirts and wide sleeves: side connectivity plus real collision. Needs a welded mesh with enough density; a 2018 report (older) needed to subdivide a low-poly skirt and still had a small leg intersection ([forum](https://blenderartists.org/t/creating-a-skirt-rig-with-cloth-sim-getting-freaky-results-when-moving-leg/701618)) | GPL | CPU | Native 5.2 | **Recommended for skirt and sleeves in stills** |
| **Cloth proxy + Surface Deform** [manual](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html) | Render mesh follows a simulated clean proxy | Render mesh keeps its topology; proxy must be clean (no doubles, no edges with >2 faces, no concave faces) | GPL | CPU | Native | **Recommended for Yue** (keeps the render mesh as is) |
| Mesh Deform cage [manual](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/mesh_deform.html) | Cage-driven deformation | Cage bridges the legs so skirt does not split; no dynamics; recipe from one forum answer ([BlenRig blog](https://studio.blender.org/blog/blenrig-4-things-you-should-know-about-mesh-deform)) | GPL | CPU | Native | Option for bulk skirt shape |
| **Blender 5.2 XPBD Cloth / Hair Dynamics** (experimental) [cloth](https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/cloth_dynamics.html), [hair](https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/hair_dynamics.html) | Simulated mesh or curves | Cloth: no self-collision yet; Pin Group pins to rest position, soft pinning possible. Hair: input is hair curves simulated as thin rods, with bendiness and root bendiness settings; hair cards not discussed; twist control (U). Both: "Only colliders with closed meshes are supported", manifold at least where collision happens | GPL | CPU | Native 5.2 | Try Hair Dynamics for hair guide curves; use classic Cloth for skirts |
| **Bendy Bones + Corrective Smooth** [B-Bones](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html) | Smooth bend and roll along chains | Fixes kinks with few bones; Corrective Smooth needs welded mesh | GPL | CPU | Native | **Do this on all chains**. Add-on compatibility with B-Bone handles (U) |
| Spline IK on a simulated curve [manual](https://docs.blender.org/manual/en/latest/animation/constraints/tracking/spline_ik.html) | Bones follow a curve | Smooth hair/braid chains; Hair Dynamics output as direct target (U) | GPL | CPU | Native | Good for the braid |
| **Easy Rigid Body** [docs](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [store](https://superhivemarket.com/products/easy-rigid-body-onion365) | Rigid-body blocks on chains, side links, leg capsules, bake to bones | Built for skirts and hair: side links "keep skirts and hair panels together"; Pro mode (a free per-collection toggle) adds diagonal links against shear for long skirts; Capsule collision on leg bones | $21.78 (struck-through $33.50) | CPU | Listing says 5.2-5.3; docs require **5.2.2+** | **Best fit for linked skirt and hair guide chains**. Vendor docs only |
| **NovaBone Dynamics** (~Aug 2026) [store](https://superhivemarket.com/products/novabone-dynamics) | Chain and Spring (jiggle) bone physics, bake to keyframes | Hair, tails, skirts; Capsule, Cylinder and Box colliders "probed as real volumes"; side links not mentioned | $5 Individual, GPL | CPU | Blender 4.5-5.2 | Cheapest option with real capsule leg colliders. Vendor claim; no reviews checked |
| **Wiggle 2: RTX Edition** v2.4.0 [extension](https://extensions.blender.org/add-ons/wiggle-2/), [versions](https://extensions.blender.org/add-ons/wiggle-2/versions/), [README](https://github.com/shteeve3d/blender-wiggle-2) | Spring bones, per-bone limits, pre-roll, bake to keys | Collides with "a specified mesh or collection" (friction, bounce, stickiness); no built-in sphere or capsule shapes; no links between chains | GPL-3.0+ | CPU (RTX is a name) | Blender 4.2 LTS+; one 5.2 display fix (v2.2.9), no formal 5.2 support statement | Free spring add-on for single chains (braid, cord). Page shows 5.0 from 19 reviews, but its breakdown (12×5, 2×4, 2×2, 3×1) averages 3.95: page inconsistent. Published 24 Apr 2026; changelog dates v2.4.0 to 28 Sep 2026 |
| Wiggle Bones 1.1.2, Jiggle Physics 4.5.3 [Wiggle Bones](https://extensions.blender.org/add-ons/wiggle-bones/), [Jiggle](https://extensions.blender.org/add-ons/jiggle-physics/) | Spring bones, bake | Wiggle Bones has experimental "Bone Pairs" collision planes between paired bones; Jiggle has no rotation limit | GPL-3.0+ | CPU | 5.2 untested | Alternatives. Original Wiggle 2 is stale (2023, older) ([releases](https://api.github.com/repos/shteeve3d/blender-wiggle-2/releases)) |
| artell Spring Bones [repo](https://github.com/artellblender/springbones) | Spring bones with a collision option | Blender 2.8-era; author calls it an "alpha-proof of concept" | Licence not stated | CPU | Blender 2.8 (older) | Stale. Do not use |
| **SpringFX** 8.x [docs](https://superhivemarket.com/products/springfx/docs) | Spring bones; bone/shape/mesh colliders; self-collision between groups; bake with pre-roll | Hair, soft clothing; no side links | $15; free tier 10 bones, no collision/bake | CPU | Blender 4.5-5.3 (page inconsistent) | Paid option for single chains |
| BoneDynamics Pro, Quick Bone Phys, BoneX, Spring Physics [BoneDynamics](https://superhivemarket.com/products/bonedynamics/faq), [Quick Bone Phys](https://blenderartists.org/t/quick-bone-phys-easy-bone-physics-for-blender/1653541), [BoneX](https://oimoyu.github.io/blender_bonex_document/en/introduction.html), [Spring Physics](https://superhivemarket.com/products/spring-physics/docs) | Bone physics | BoneDynamics Cloth mode drives bones from cloth; BoneX skirt demo with some penetration ([80.lv](https://80.lv/articles/here-s-how-to-simulate-a-lifelike-3d-skirt-in-blender)); Spring Physics has no real collision | Commercial | CPU | BoneX 5.2 (U) | Secondary options |
| **BoneBake / DemBones** [BoneBake](https://superhivemarket.com/products/bonebake/docs), [DemBones](https://blendermarket.com/products/blender-dembones) | Cloth sim baked into bones plus skinned mesh | Cloth-quality skirts as bones; 0.05 mm match (vendor claim) | Commercial | CPU | Blender 4.2+ | Only if you need bones afterwards |
| mmd_tools rigid bodies [repo](https://github.com/MMD-Blender/blender_mmd_tools) | Rigid-body skirt/hair chains | Needs PMX rigid bodies; skirt clipping reported; Blender rigid bodies crash-prone | GPL-3.0 | CPU | Blender 4.2-5.2 | Only for PMX route |
| VRM spring bones [VRM add-on](https://extensions.blender.org/add-ons/vrm/), [bake helper](https://www.github.com/Meringue-Rouge/VRM-Spacing-Animation-Baking) | Spring data, bake (VRM 1.0 only) | Independent chains with sphere/capsule colliders | GPL/MIT | CPU | Native | Extra conversion work for a Biped rig |
| HairFlow, Pro Hair Suite [HairFlow](https://superhivemarket.com/products/hairflow), [Pro Hair Suite](https://superhivemarket.com/products/blender-pro-hair-suite-addon/docs) | Cards to curves; curve sim | Driving original cards back from curves (U) | Commercial | CPU | HairFlow 4.0-5.2 | Optional hair route |
| HOOD and neural garment models (2023-26) [HOOD](https://github.com/Dolorousrtur/HOOD), [HyperBones](https://arxiv.org/html/2605.20460) | Garment vertex positions | Mostly SMPL-bound; no hair | HOOD MIT; others unreleased (U) | CUDA | Poor | Not better than Blender cloth for stills |
| UniRig spring-bone prediction [paper](https://arxiv.org/html/2504.12451) | Spring attributes (paper only) | Not released; training sim ignores collisions | MIT | ≥8 GB | — | Not available |
| HairDeck (Oct 2026) [abs](https://arxiv.org/abs/2610.40599) | New hair cards plus spring chains from an image | Does not rig existing hair | No code (U) | (U) | — | Not applicable |
| Design references: Magica Cloth 2, VRChat PhysBones, KawaiiPhysics [Magica](https://magicasoft.jp/en/mc2_bonecloth_mesh/), [PhysBones](https://creators.vrchat.com/common-components/physbones), [Kawaii](https://github.com/pafuhana1213/KawaiiPhysics/wiki/Tutorial-Skirt-en) | Runtime physics in Unity/UE | Side links between skirt chains, edge collision, thigh capsules, hinge/angle limits | Commercial / proprietary / free | — | Not in Blender | Copy the ideas: side links, leg capsules, angle limits |

### 3.5 Pose sources and retargeting

Retargeting moves body animation from one skeleton to another. All retargeters found leave hair and skirt bones unanimated unless you map them by hand. That is fine here: drive them with physics afterwards ([RetargetKit](https://superhivemarket.com/products/retargetkit/docs), [ARP Remap](https://www.lucky3d.fr/auto-rig-pro/doc/remap_doc.html)).

| Name | What it outputs | Hair / skirt | Code / licence | Hardware | Blender fit | Verdict |
|---|---|---|---|---|---|---|
| **RetargetKit** 1.3.0 [docs](https://superhivemarket.com/products/retargetkit/docs) | Retargeted action; auto-maps 11 rig families incl. **3ds Max Biped**; aligns limb rest orientations | Unshared bones left out | $9.99 | CPU | Blender 4.2-5.2 | **Use for Bip001**, after the Step 5 test |
| Retarget (KBS-DEV) 5.2.0 [extension](https://extensions.blender.org/add-ons/retarget/) | Retargeted action; presets Mixamo/UE/VRoid/MMD/Daz/ARP | Not documented | GPL, free | CPU | Blender 5.0+; one reviewer says it broke on 5.1 | Free fallback, needs custom Biped preset |
| Rig Bridge, ARP Remap, Rokoko add-on, Expy Kit, KeeMap [Rig Bridge](https://extensions.blender.org/add-ons/humanoid-remap-studio/), [ARP Remap](https://www.lucky3d.fr/auto-rig-pro/doc/remap_doc.html), [Rokoko](https://github.com/Rokoko/rokoko-studio-live-blender), [Expy](https://github.com/pKrime/Expy-Kit), [KeeMap](https://github.com/nkeeline/Keemap-Blender-Rig-ReTargeting-Addon) | Retargeting | Manual mapping only | Various (GPL/LGPL/commercial) | CPU | Expy/KeeMap/Rokoko 5.x (U) | Alternatives |
| **CMU mocap** (2000s, older) [FAQ](https://mocap.cs.cmu.edu/faqs.php) | ~2,600 BVH/ASF clips | Body only | Free to copy, modify, redistribute | — | BVH import | **Licence-clean** |
| Mixamo animations [FAQ thread](https://community.adobe.com/t5/mixamo-discussions/mixamo-faq-licensing-royalties-ownership-eula-and-tos/td-p/13234775) | FBX clips | Body only | Free; Adobe says ML training is excluded ([thread](https://community.adobe.com/t5/mixamo-discussions/mixamo-license-for-machine-learning-datasets/m-p/14736249)) | — | FBX | **Avoid for LoRA data** |
| AMASS, Motion-X [AMASS](https://amass.is.tue.mpg.de/license.html), [Motion-X](https://github.com/IDEA-Research/Motion-X) | SMPL-family motion | Body only | Non-commercial; AMASS forbids training commercial models | — | Via SMPL-X add-on ([MPI](https://is.mpg.de/code/smpl-x-for-blender-and-unity)) | Personal/research only |
| BONES-SEED (Mar 2026) [HF](https://huggingface.co/datasets/bones-studio/seed) | 142,220 BVH motions (114 GB) | Body only | Custom licence; AI-training terms (U) | — | BVH | Check licence first |
| Rokoko free moves, Anderson Rohr packs, ActorCore free [Rokoko](https://rokoko.com/pricing/), [Rohr](https://www.cgchannel.com/2026/09/download-130-free-fbx-mocap-moves-from-anderson-rohr/), [ActorCore](https://actorcore.reallusion.com/motion/free) | FBX | Body only | Commercial use allowed; ML training terms (U) | — | FBX | Ask vendors about training use |
| **Kimodo** (NVIDIA, Apr 2026) [repo](https://github.com/nv-tlabs/kimodo) | Text/keyframe-controlled motion (NPZ) | Body only | Code Apache-2.0; SOMA-SEED weights commercial-ready ([card](https://huggingface.co/nvidia/Kimodo-SOMA-SEED-v1.1)); SMPL-X checkpoint non-commercial | <3 GB with text encoder on CPU: fits 3050 Ti | Needs SOMA-to-Biped retarget; AnimoFlow adds BVH/FBX ([AnimoFlow](https://github.com/AnimoFlow/comfyui-animoflow), AGPL) | Good local pose generator |
| HY-Motion 1.0 (Dec 2025) [repo](https://github.com/Tencent-Hunyuan/HY-Motion-1.0) | SMPL-H motion from text | Body only | Licence file not named on page; MIT per mirror (U) | 24-26 GB: rent 5090 | Retarget | Optional on Vast |
| MDM, AnyTop, MotionGPT3, MoMask++ [MDM](https://github.com/GuyTevet/motion-diffusion-model), [AnyTop](https://github.com/anytop2025/anytop) | Motion | Body only (AnyTop: any skeleton, BVH) | MIT code; data non-commercial (inferred) | Small GPU | Retarget / BVH | Research |
| Rokoko Create, Uthana, SayMotion, Cascadeur [Rokoko Create](https://www.cgchannel.com/2026/04/rokoko-create-generates-full-body-animations-for-free/), [Uthana](https://uthana.com/terms), [SayMotion](https://deepmotion.com/doc/saymotion), [Cascadeur](https://cascadeur.com/plans) | FBX/BVH motion | Body only | Commercial; ML-training terms (U) | Cloud / desktop | Retarget | Optional |
| **toyxyz RGB MoCap** (Nov 2026) [repo](https://github.com/toyxyz/toyxyz_RGBMocap) | Video to BVH in **3ds Max Biped** layout, FBX, Blender project | Body plus fingers | App MIT; models keep own licences (FlowHMR, PromptHMR non-commercial) | ~2.8-3.9 GB peak: may fit 3050 Ti | Best Biped fit found | **Use for reference-video poses** |
| **SAM 3D Body + MHR** (Nov 2025) [repo](https://github.com/facebookresearch/sam-3d-body) | Body mesh and rig from one image | Long skirts/hair hide legs (U) | SAM License allows commercial use with use limits ([LICENSE](https://raw.githubusercontent.com/facebookresearch/sam-3d-body/main/LICENSE)); MHR Apache-2.0 | VRAM (U); native ComfyUI ([docs](https://docs.comfy.org/tutorials/utility/sam3d-body.md)) | FBX export via node pack | Best licence for pose-from-image |
| PromptHMR, CameraHMR, Multi-HMR, 4D-Humans, SMPLest-X [PromptHMR](https://github.com/yufu-wang/PromptHMR), [Multi-HMR licence](https://huggingface.co/spaces/naver/multi-hmr/blob/bac33d63480e549ddd799f63a7be4f28e0df07b6/Multi-HMR_License.txt) | SMPL/SMPL-X | Not addressed | Mostly non-commercial (SMPL licence) ([SMPL-X](https://smpl-x.is.tue.mpg.de/modellicense.html)) | GPU | Via SMPL add-on | Personal use only |
| Anime-specific pose estimation | — | No 2025-26 3D-from-anime-art estimator found; only a 2022 2D keypoint method (older) ([WACV 2022](https://arxiv.org/pdf/2108.01819)) | — | — | — | Gap |

---

## 4. Step-by-step pipeline

The steps are for Blender 5.2 on Windows. All steps run on the local laptop except the optional learned rigger. Check quality at every "Check" line before moving on.

### Step 0. Work on copies

Keep the original imported rip untouched as a backup. Make a working copy of mesh and armature and **render the welded working copy**; welding keeps the per-corner UV layout ([cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html)), so there is no need to go back to the seam-split original.

Do not plan to copy weights back with Data Transfer Topology mapping: it matches by index and needs "the same number of elements" in the same order, which welding breaks ([Data Transfer](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html)). A cloth result is a shape, not weights, so it cannot be copied back as weights anyway. If you must keep the original topology, drive the original from the welded copy with Surface Deform (welded copy as the target) ([Surface Deform](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html)), or copy weights with Data Transfer "Nearest Vertex" mapping ([Data Transfer](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html)).

### Step 1. Clean the mesh

1. Apply scale and rotation. If the model is tiny, scale it to real size; bone heat fails at tiny scale ([#84609](https://projects.blender.org/blender/blender/issues/84609)).
2. **Look for duplicated layers before welding.** Mobile rips often have back-face copies of hair and cloth (unconfirmed for this model). Select a hair card or skirt face, Select Linked, and see whether a second sheet sits on the same spot. Merge by Distance would collapse such layers into duplicate or non-manifold faces (inferred). Delete or separate the extra layer first.
3. **Separate** (P > By Material or Selection) into objects: body, hair cards, braid, skirt (front and back panels **together in one object**), sleeves, hip cord. Separate objects make per-part binding easier and stop the weld from fusing parts that only touch.
4. **Merge by Distance per object**, with a very small threshold. Turn on the "Sharp Edges" option so custom split normals stay sharp ([cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html)). Large thresholds can merge coincident UVs unpredictably ([T84419](https://developer.blender.org/T84419), [#78916](https://projects.blender.org/blender/blender/issues/78916)). The Zip Merge add-on is an option for clothing seams ([store](https://superhivemarket.com/products/zipmerge)).
5. Delete Loose, then Degenerate Dissolve ([cleanup](https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html)).
6. **Hair: count strands.** On the hair object, Separate > By Loose Parts (on a copy) and count the parts. Welding cards that touch at the roots fuses them into one mass, and SwayRig then gives a connected mass "one chain" unless you separate it into strands first ([SwayRig docs](https://superhivemarket.com/products/swayrig/docs)). If the count dropped to a few blobs, split the roots again by hand.

Checks:

- UV editor shows the same island layout as before; render one frame with textures; no visible seams or shading breaks.
- **Legs fully present under the skirt?** Game rips often delete or reduce geometry hidden under a long skirt (unconfirmed for Yue). If the legs are missing or very low-poly, plan capsule proxies in Step 6A.

### Step 2. Body skeleton

- **Yue:** keep Bip001 body bones and any existing body weights.
- **Yue, existing skirt and hair chains:** before building new chains, test the game's own secondary bones. Rotate the 5-bone skirt chains and hair chains a little (near-rest poses) and look for clean deformation. If the original weights are usable, keep them for small poses and only replace them, or switch to cloth, for the large poses that kink (judgement).
- **Any other model:** Auto-Rig Pro Smart (humanoid in T or A pose, fingers spread, palms down; Guess Markers only for symmetrical characters) ([ARP docs](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html)). Free alternatives: Rigify meta-rig ([Rigify](https://docs.blender.org/manual/de/dev/addons/rigify/rig_types/skin.html)), or Mesh2Motion run locally for a template body skeleton ([repo](https://github.com/scottpetrovic/mesh2motion-app)).
- **Optional learned body rig (not for Yue):** SkinTokens on a rented GPU (≥14 GB; RTX PRO 6000 or 5090, Linux image). It is **not for Yue**: a user report shows a twist-bone biped getting scrambled weights, with the head moving the skirt, and Bip001 normally has twist bones ([#12](https://github.com/VAST-AI-Research/SkinTokens/issues/12)). On other models, **keep its bpy server off the public internet** and reach it through an SSH tunnel, because it unpickles network requests ([#16](https://github.com/VAST-AI-Research/SkinTokens/issues/16)). Expect the 52-joint humanoid only. Apply the bone-tail fix ([#8](https://github.com/VAST-AI-Research/SkinTokens/issues/8)). Whether its body weights beat AAS or VHDS on a game mesh is unconfirmed.

Check: rotate each limb 90 degrees in Pose mode; joints bend at the right place.

### Step 3. Secondary chains

**First choose, per garment, cloth or bones.** For stills, the skirt and wide sleeves are best done with cloth (Step 6A): if you take that route, build no skirt or sleeve chains here. Build chains only for hair, the braid, the hip cord, and for any garment you want as a reusable bone rig (Step 6B).

Rules that matter, from the sources:

- One chain set per garment, parented to pelvis (skirt, cord) or head (hair) ([SwayRig](https://superhivemarket.com/products/swayrig/docs)).
- **SwayRig on Bip001, test first.** SwayRig finds the parent bone by name for VRoid, VRM, Unity humanoid, Cats and Mixamo rigs; Bip001 is not listed ([docs](https://superhivemarket.com/products/swayrig/docs)). Run it once on a test copy and confirm the skirt root lands on "Bip001 Pelvis". If not, pick the Parent Bone by hand. SwayRig targets the VRChat/Unity workflow: it adds no PhysBone and no leg colliders, so all physics comes from Step 6.
- Skirt (bone route only): a ring of chains across the width, not one chain per panel. SwayRig Skirt mode puts chains around the skirt from waist to hem, default 8, mirrored; use more bones than the current 5 if you will bend it a lot. Its "Tail, Ribbon, Ears" mode gives one chain per attached piece (the docs suggest it for aprons), which would repeat the twisting problem on a long panel, so select both panels together for Skirt mode ([SwayRig docs](https://superhivemarket.com/products/swayrig/docs)). With ARP, a Kilt limb with "Collide with Legs" ([ARP](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html)).
- **Hair: guide chains, not one chain per card.** Independent chains let neighbouring cards drift apart, which is the spiky failure ([PhysBones](https://creators.vrchat.com/common-components/physbones)). Build a modest number of guide chains (for example, one per hanging lock) and weight each card across its neighbouring guide chains. SwayRig Hair mode does this grouping itself: "strands that hang together share a chain", up to 12 by default, and weights blend between neighbouring chains ([docs](https://superhivemarket.com/products/swayrig/docs)). Other chain builders: Hair Bone Generator (bone chain along each strand) ([extension](https://extensions.blender.org/add-ons/hair-bone-generator/)), CC Blender Tools "Bones from Cards" ([CC Tools](https://soupday.github.io/cc_blender_tools/spring-bones.html)), or GroomForge Pro if you start from guide curves ([store](https://superhivemarket.com/products/groomforge)). With these, merge or reduce chains so neighbouring cards share them.
- Braid and hip cord: one chain each (SwayRig "Tail, Ribbon, Ears" mode, ARP Spline IK with twist controller).
- Turn the chain bones into **Bendy Bones** (2-4 segments each, connected, so handles are automatic) ([B-Bones](https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html)). Whether a given spring add-on respects B-Bone handles is unconfirmed: test, or bake the simulation to keys first.

Check: chains follow the centre of each garment piece or lock, tips at the hem or hair tip; neighbouring hair cards share chains.

### Step 4. Skin weights

1. Body: AAS or VHDS on body plus closed clothing, or keep the rip's weights. Set influences to 4 if you will export ([AAS FAQ](https://jessyleite.dev/posts/autoskin-faq/)).
2. Each skirt, sleeve or hair group: bind only to its own chains plus parent bone. Ways: Weight Paint > "Assign Automatic from Bones" with the subset selected; ARP "Selected Bones Only"; VHDS "Use Selected Bones"; AAS "Only Selected"; or turn Deform off on leg bones during the bind ([weight paint](https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html), [VHDS](https://superhivemarket.com/products/voxel-heat-diffuse-skinning), [AAS](https://superhivemarket.com/products/adaptive-auto-skinning)). If SwayRig built the chains, it already wrote blended weights; check them rather than rebinding.
3. Sleeves attached near the arm: robust weight transfer from the arm is an option ([Jinxxy add-on](https://jinxxy.com/SentFromSpaceVR/robust-weight-transfer); Blender 5.2 support unconfirmed).
4. Clean up: Smooth (subset), Limit Total = 4, Normalize All, Clean ([weight paint](https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html)).
5. Add Corrective Smooth after the Armature modifier for joint creases ([manual](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/corrective_smooth.html)).

Check: weight-paint view of each leg bone shows zero on the skirt; head bone shows zero on hair below the roots; each hair card has weight from more than one guide chain where it sits between them; render a wide-leg pose and a raised-arm pose; look for cracks at former UV seams.

### Step 5. Poses

1. **Test RetargetKit on Bip001 first.** It lists 3ds Max Biped among its 11 rig families ([docs](https://superhivemarket.com/products/retargetkit/docs)), but whether it recognises the "Bip001" prefix of this rip is unconfirmed. Retarget one short CMU clip and check that arms, legs and spine map. If not, map by hand or use the KBS-DEV Retarget add-on with a custom preset ([extension](https://extensions.blender.org/add-ons/retarget/)).
2. Body motion: retarget from CMU BVH, licence-checked packs, Kimodo output, or your own reference video through toyxyz RGB MoCap (exports Biped-layout BVH) ([CMU](https://mocap.cs.cmu.edu/faqs.php), [Kimodo](https://github.com/nv-tlabs/kimodo), [toyxyz](https://github.com/toyxyz/toyxyz_RGBMocap)).
3. Store chosen frames in the Pose Library; Blender 5.2 now converts Euler/quaternion rotation modes there, which matters for Biped rigs with mixed modes ([5.2 notes](https://developer.blender.org/docs/release_notes/5.2/animation_rigging/)).
4. For every still, build a short action: bind pose at the first frame, target pose some frames later, hold. This is the pre-roll that Step 6 needs: the cloth manual warns that if you skip far ahead the simulator "may not be able to compute" an accurate shape for that frame ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)). The manual gives no frame count; choose by testing.

### Step 6. Secondary motion for artifact-free stills

**6A. Skirt and wide sleeves: cloth (recommended)**

1. **One proxy per garment.** For Yue, use the proxy route and keep the render mesh as is: make one simple, welded, evenly spaced proxy per garment (one for the whole skirt with front and back panels in the same object, one per sleeve). Simulate the proxy and bind the real mesh to it with Surface Deform (Bind at rest). The proxy must have no doubles, no edges with more than 2 faces, no concave faces ([Surface Deform](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html)). Give the proxy enough density instead of subdividing the game mesh; subdividing the render mesh would also change what the weights and Corrective Smooth act on (judgement). The simpler alternative, Cloth directly on the welded skirt object, is fine for other models.
2. **Keep both skirt panels in one cloth object.** If they meet at the side seams, join them with Sewing springs ([shape settings](https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html)) and turn on self-collision, so front and back cannot pass through each other between the legs. Two separate cloth objects would need Collision on each as well (inferred).
3. Modifier order: the cloth result follows the stack order, and the Cloth modifier "can interact with other modifiers, such as Armature" ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)). Put Armature first and Cloth below it, so pinned vertices follow the bones (common practice, U on exact wording).
4. Pin Group = waistband (or sleeve cuff at the arm). Pinned vertices follow the armature; the rest simulate ([shape settings](https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html)).
5. Add Collision physics to the body (legs, hips, arms). The cloth must not penetrate any collision object, or the simulation becomes unstable ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)). If the Step 1 check found missing or very low-poly legs, use capsule meshes parented to the thigh and calf bones as Collision objects instead, and raise their outer collision thickness (common practice, U).
6. Play from the bind pose into the target pose. Never jump straight to the pose ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)).
7. At the settled frame, **Apply** the Cloth modifier on a duplicate: applying "freezes" the mesh shape at that frame and removes the modifier ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)).
8. Optional: Rest Shape Key to start from a pre-draped shape ([shape settings](https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html)).

Avoid Blender 5.2 XPBD Cloth Dynamics for skirts for now: no self-collision, and colliders must be closed manifold meshes ([manual](https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/cloth_dynamics.html)).

Check: orbit the camera around thighs and crotch; no leg pokes through; front and back panels do not cross; no stretched triangles; no gaps at former seams.

**6B. Skirt via bones (only if you want a reusable rig)**

1. **Update Blender to 5.2.2 or later** before installing Easy Rigid Body; its docs require 5.2.2+ even though the listing says 5.2-5.3 ([docs](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [store](https://superhivemarket.com/products/easy-rigid-body-onion365)).
2. Easy Rigid Body: chains become blocks with side links; tick **Pro** (a free toggle, not a paid tier) for diagonal links on long skirts; add Capsule collision blocks on the leg bones; Bake to Bones at the end ([docs](https://superhivemarket.com/products/easy-rigid-body-onion365/docs)).
3. Cheaper alternative with real capsule leg colliders: NovaBone Dynamics ($5); it does not mention side links, so expect gaps between chains (vendor claim) ([store](https://superhivemarket.com/products/novabone-dynamics)).
4. Or ARP Kilt collisions plus Limit Rotation constraints on skirt bones, the Blender form of PhysBones angle limits ([ARP](https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html), [PhysBones](https://creators.vrchat.com/common-components/physbones), [forum](https://blenderartists.org/t/make-skirt-rig-react-to-leg-movement/1563573)). KawaiiPhysics' skirt rules carry over: thigh and knee-to-calf capsules, soft links between neighbouring chains, more damping, smaller limit angles ([guide](https://github.com/pafuhana1213/KawaiiPhysics/wiki/Tutorial-Skirt-en)).

**6C. Hair and braid**

The requirement: **no single card may move on its own.** Every card follows either a linked set of guide chains or a smooth shell.

1. **Linked guide chains (bone route):** simulate the Step 3 guide chains with Easy Rigid Body, whose side links keep "skirts and hair panels together" ([docs](https://superhivemarket.com/products/easy-rigid-body-onion365/docs)). The cards follow through their blended weights from Step 4. Same 5.2.2+ requirement as 6B.
2. **Shell route (alternative):** model a smooth, low-res, welded shell over the hair mass, simulate it with Cloth (pinned at the scalp, head and shoulders as colliders), and drive the cards from it with Surface Deform ([Surface Deform](https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html)) (inferred: the same proxy idea as 6A).
3. Colliders: head, neck, shoulders, upper back. For Wiggle 2, colliders are **mesh objects** in a collision collection (low-poly UV spheres or capsule meshes); it has no built-in sphere or capsule shapes ([README](https://github.com/shteeve3d/blender-wiggle-2)). Easy Rigid Body and NovaBone have capsule shapes ([ERB](https://superhivemarket.com/products/easy-rigid-body-onion365/docs), [NovaBone](https://superhivemarket.com/products/novabone-dynamics)).
4. Root stiffness high, tip stiffness low; damping up until no jitter.
5. Bake to keyframes with pre-roll and take the settled frame ([Wiggle 2 README](https://github.com/shteeve3d/blender-wiggle-2), [ERB](https://superhivemarket.com/products/easy-rigid-body-onion365/docs)).
6. **Braid and hip cord:** these are single chains, so independent spring physics is fine: Wiggle 2 RTX Edition (free) or SpringFX (paid) ([RTX](https://extensions.blender.org/add-ons/wiggle-2/), [SpringFX](https://superhivemarket.com/products/springfx/docs)). Or Spline IK onto a smooth curve (hand-drawn or simulated) ([Spline IK](https://docs.blender.org/manual/en/latest/animation/constraints/tracking/spline_ik.html)).

Check: no hair through the shoulders or face; no single card sticking out (the old "spiky" failure); neighbouring cards stay together; strands keep their twist.

### Step 7. Cameras, poses and dataset render (LoRA)

From the community guides (anecdotal, 2023-2025, partly older):

- **Count**: about 35-150 images, about 75-100 ideal ([rentry](https://rentry.co/lora-dataset-creation)); a VRoid guide uses about 50 ([guide](https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption)).
- **Framing split**: about 50% waist-up, 20% face close-ups, 30% other (back, profile, distant, full body with feet) ([rentry](https://rentry.co/lora-dataset-creation)). Cover front, side, back and diagonal views ([guide](https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption)).
- **Poses to avoid**: poses where the skirt clips the legs, such as crouching, unless the cloth step handles them ([guide](https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption)). Prefer standing, walking, turning, sitting on a raised surface; check each with 6A.
- **Render settings**: 2048 px with high anti-aliasing to keep hair detail; wind and blinking off ([guide](https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption)).
- **Backgrounds**: vary backgrounds and crops so the LoRA does not learn one background ([rentry](https://rentry.co/lora-dataset-creation)); plain white is another practice ([HackMD](https://hackmd.io/@reneil1337/avatar-lora)).
- **Captions**: WD14 tags plus trigger and class tag; drop tags for constant traits, keep tags for things that vary; tag "3D" ([CivArchive](https://civarchive.com/articles/11814)). Optional img2img at denoise about 0.25-0.5 to reduce the 3DCG look, keeping some originals ([guide](https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption)).
- **Automation reference**: Duhzit Wit Tools renders random poses with captions from a VRM, but does no physics ([repo](https://github.com/HowieDuhzit/Duhzit-Wit-Tools)).

Final check per image: zoom to 100% on hem, crotch, armpits, shoulders under hair, and former UV seams.

### Step 8. Fallback: skip rigging for the hardest poses (optional)

For poses where the cloth or hair still fails (deep crouches, big kicks), you do not have to rig your way there. Your own ComfyUI stack already has an angle workflow and an image-edit workflow:

- `E:\Projects\comfortable-vastai\catalog\workflows\character-angles.api.json`: Qwen-Image-Edit 2511 with a "multiple-angles" LoRA and a camera-angle node, for new viewpoints of one input image.
- `E:\Projects\comfortable-vastai\catalog\workflows\qwen21-edit.api.json`: Qwen Image 2.1 image edit, for prompt-driven pose or detail changes.

Feed them a few clean renders from Steps 6-7 and generate the missing poses or views. Risk: the edit model can drift off-model (face, costume details, hair pattern), and a LoRA trained on drifted images learns the drift (judgement). Keep these images a small share of the set, compare each against the clean renders, and drop any that change the design.

---

## 5. Risks, licences and open questions

### Risks

- **Unwelded mesh**: heat weights, smoothing, inpainting and cloth all fail or crack at seams ([#45493](https://projects.blender.org/blender/blender/issues/45493), [preprint](https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/preprint.pdf)). Welding with too large a threshold can merge UVs ([T84419](https://developer.blender.org/T84419)). Welding the whole rip at once can fuse touching hair cards and duplicated layers (Step 1).
- **Independent hair chains**: neighbouring cards drift apart and spike; use linked guide chains or a shell (Step 6C).
- **Learned rigger setup on rented Blackwell GPUs**: UniRig, Puppeteer and MagicArticulate pin old CUDA stacks with no sm_120 support ([PyTorch forum](https://discuss.pytorch.org/t/nvidia-geforce-rtx-5090-with-cuda-capability-sm-120-is-not-compatible-with-the-current-pytorch-installation/216518)); Windows is unsupported or broken for most ([UniRig](https://api.github.com/search/issues?q=repo:VAST-AI-Research/UniRig+windows), [MIA #15](https://github.com/jasongzy/Make-It-Animatable/issues/15)).
- **Security**: SkinTokens' demo server unpickles network requests on 0.0.0.0 ([#16](https://github.com/VAST-AI-Research/SkinTokens/issues/16)).
- **Vendor-only evidence**: SwayRig (zero reviews), Easy Rigid Body, NovaBone, AAS benchmark and VHDS "never fails" are vendor claims ([SwayRig ratings](https://superhivemarket.com/products/swayrig/ratings), [AAS](https://superhivemarket.com/products/adaptive-auto-skinning)). Learned-rigger rankings come from the authors' own papers.
- **Add-on compatibility on 5.2**: listed by the vendor as 5.2-compatible (not tested here) for ARP, AAS, VHDS, SwayRig, NovaBone, GroomForge, RetargetKit, and for Easy Rigid Body **only from 5.2.2**; Wiggle 2 RTX lists "4.2 LTS and newer" with one 5.2 display fix; unconfirmed for the robust-weight-transfer add-on, Wiggle Bones, Jiggle Physics, BoneX, CC Blender Tools.
- **Spring chains alone**: legs can pass between skirt chains ([PhysBones](https://creators.vrchat.com/common-components/physbones)). Use cloth or side links.
- **Image-edit fallback**: off-model drift (Step 8).
- **Uploading the rip to cloud riggers** (Meshy, Tripo, Mixamo, public HF Spaces): the asset is someone else's IP; Meshy's free plan applies CC BY to output ([Meshy pricing](https://docs.meshy.ai/en/webapp/pricing)). Mesh2Motion can run locally instead ([repo](https://github.com/scottpetrovic/mesh2motion-app)).

### Licences

| Item | Restriction | Source |
|---|---|---|
| TailorRig dataset | Academic research only | [HF](https://huggingface.co/datasets/tencent/TailorRig) |
| RigAnything | Non-commercial academic research and teaching; revocable | [LICENSE](https://github.com/Isabella98Liu/RigAnything/blob/main/LICENSE.md) |
| Puppeteer skinning | PartField NVIDIA licence, non-commercial; Michelangelo GPL-3.0 | [PartField](https://github.com/nv-tlabs/PartField/blob/main/LICENSE), [Michelangelo](https://github.com/ChaoyueSong/Michelangelo) |
| MIA v2 | Hunyuan3D 2.1 licence excludes EU, UK, South Korea | [licence](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE) |
| SkinTokens | MIT plus a GPL subfolder; weights and training-data rights unanswered | [#9](https://github.com/VAST-AI-Research/SkinTokens/issues/9) |
| Mesh2Motion | Code MIT, assets CC0 | [repo](https://github.com/scottpetrovic/mesh2motion-app) |
| Blender extensions-platform add-ons (Hair Bone Generator, Wiggle 2 RTX) | GPL-3.0-or-later | [Hair Bone Generator](https://extensions.blender.org/add-ons/hair-bone-generator/), [Wiggle 2](https://extensions.blender.org/add-ons/wiggle-2/) |
| Mixamo animations | Adobe excludes training ML models | [thread](https://community.adobe.com/t5/mixamo-discussions/mixamo-license-for-machine-learning-datasets/m-p/14736249), [FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html) |
| AMASS | Non-commercial; forbids training commercial models | [licence](https://amass.is.tue.mpg.de/license.html) |
| SMPL-X, PromptHMR, Multi-HMR, CameraHMR | Non-commercial | [SMPL-X](https://smpl-x.is.tue.mpg.de/modellicense.html), [PromptHMR](https://raw.githubusercontent.com/yufu-wang/PromptHMR/main/LICENSE), [Multi-HMR](https://huggingface.co/spaces/naver/multi-hmr/blob/bac33d63480e549ddd799f63a7be4f28e0df07b6/Multi-HMR_License.txt), [CameraHMR](https://camerahmr.is.tue.mpg.de) |
| Kimodo SMPL-X RP checkpoint | NVIDIA R&D, non-commercial (SOMA-SEED weights are commercial-ready) | [repo](https://github.com/nv-tlabs/kimodo), [card](https://huggingface.co/nvidia/Kimodo-SMPLX-RP-v1) |
| CMU mocap | Free to copy, modify, redistribute | [FAQ](https://mocap.cs.cmu.edu/faqs.php) |
| SAM 3D Body | Commercial use allowed, with acceptable-use limits | [LICENSE](https://raw.githubusercontent.com/facebookresearch/sam-3d-body/main/LICENSE) |
| Rokoko, Rohr, ActorCore, BONES-SEED, Uthana | Commercial use stated or custom; ML-training terms unconfirmed | [Rokoko](https://rokoko.com/pricing/), [Rohr](https://www.cgchannel.com/2026/09/download-130-free-fbx-mocap-moves-from-anderson-rohr/), [BONES-SEED](https://huggingface.co/datasets/bones-studio/seed), [Uthana](https://uthana.com/terms) |
| Ripped Arena of Valor model | Third-party IP regardless of tool licences | (general caution; no specific ToS checked) |

### Open questions

1. Will TailorRig release code and weights, and under what licence? Re-check on or after 2027-01-05: repo live, weights present, licence ([repo](https://github.com/Tencent/TailorRig)).
2. Does the Yue rip carry the game's original skin weights on Bip001 and its secondary bones, and are they usable for near-rest poses? (Step 2 test.)
3. Does SwayRig accept "Bip001 Pelvis" as the skirt parent, and does RetargetKit recognise the Bip001 prefix? (Step 3 and Step 5 tests.)
4. Does the rip have duplicated back-face layers, and are the legs complete under the skirt? (Step 1 checks.)
5. Do Wiggle 2 RTX, SpringFX or Easy Rigid Body respect Bendy Bone handles? Unconfirmed.
6. Can Blender 5.2 Hair Dynamics output drive a Spline IK target directly, or does it need baking to a Curve object? Unconfirmed ([hair dynamics](https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/hair_dynamics.html)).
7. Does AAS fit in 4 GB VRAM? Unconfirmed; CPU mode exists ([FAQ](https://jessyleite.dev/posts/autoskin-faq/)).
8. How many pre-roll frames does a skirt need? The manual gives no number; test per pose ([cloth introduction](https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html)).
9. Do Mixamo's ML exclusion and other mocap terms cover rendered frames used to train a LoRA? Not settled in public answers ([thread](https://community.adobe.com/t5/mixamo-discussions/mixamo-license-for-machine-learning-datasets/m-p/14736249)).
10. **Searches not yet run** (search budget used up during this revision): 2025-2026 arXiv papers on garment-aware or hair-aware skinning; Hunyuan/Tencent HY 3D open rigging releases after Sep 2026; Tripo or UniRig 2.0; Blender extensions tagged "rigging" from Sep to Nov 2026; Marvelous Designer 2025-26 avatar animation for draping existing garments; Houdini licence cost.
11. What the research did not cover: no hands-on test of any tool on the Yue model; no independent benchmark of any tool on long anime hair or skirts.

---

## 6. Sources

Learned rigging
- https://arxiv.org/html/2611.02902v2
- https://arxiv.org/abs/2611.02902
- https://github.com/Tencent/TailorRig
- https://huggingface.co/datasets/tencent/TailorRig
- https://arxiv.org/html/2602.04805
- https://arxiv.org/html/2602.04805v2
- https://raw.githubusercontent.com/VAST-AI-Research/SkinTokens/main/README.md
- https://raw.githubusercontent.com/VAST-AI-Research/SkinTokens/main/configs/skeleton/vroid.yaml
- https://github.com/VAST-AI-Research/SkinTokens/issues/8
- https://github.com/VAST-AI-Research/SkinTokens/issues/9
- https://github.com/VAST-AI-Research/SkinTokens/issues/12
- https://github.com/VAST-AI-Research/SkinTokens/issues/16
- https://huggingface.co/VAST-AI/SkinTokens
- https://huggingface.co/spaces/VAST-AI/SkinTokens
- https://arxiv.org/html/2504.12451
- https://raw.githubusercontent.com/VAST-AI-Research/UniRig/main/README.md
- https://github.com/VAST-AI-Research/UniRig
- https://github.com/VAST-AI-Research/UniRig/issues/46
- https://github.com/VAST-AI-Research/UniRig/issues/50
- https://api.github.com/search/issues?q=repo:VAST-AI-Research/UniRig+windows
- https://github.com/PozzettiAndrea/ComfyUI-UniRig
- https://arxiv.org/html/2508.10898v1
- https://github.com/Seed3D/Puppeteer/blob/main/skeleton/README.md
- https://github.com/Seed3D/Puppeteer/blob/main/skeleton/demo.py
- https://github.com/Seed3D/Puppeteer/blob/main/skinning/main.py
- https://github.com/Seed3D/Puppeteer/blob/main/.gitmodules
- https://github.com/Seed3D/Puppeteer/issues/17
- https://github.com/nv-tlabs/PartField/blob/main/LICENSE
- https://github.com/ChaoyueSong/Michelangelo
- https://raw.githubusercontent.com/Seed3D/MagicArticulate/main/README.md
- https://arxiv.org/html/2502.12135v2
- https://github.com/Seed3D/MagicArticulate/issues/15
- https://github.com/Seed3D/MagicArticulate/issues/17
- https://github.com/Seed3D/MagicArticulate/issues/19
- https://github.com/Seed3D/MagicArticulate/issues/31
- https://arxiv.org/html/2411.18197v2
- https://github.com/jasongzy/Make-It-Animatable/blob/v2/app_v2.py
- https://github.com/jasongzy/Make-It-Animatable/blob/main/LICENSE
- https://github.com/jasongzy/Make-It-Animatable/issues/15
- https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE
- https://arxiv.org/html/2502.09615v2
- https://huggingface.co/Isabellaliu/RigAnything/raw/main/config.yaml
- https://github.com/Isabella98Liu/RigAnything/blob/main/LICENSE.md
- https://github.com/Isabella98Liu/RigAnything/issues/3
- https://arxiv.org/html/2411.17423
- https://github.com/yisuanwang/DRiVE
- https://arxiv.org/abs/2607.27982
- https://arxiv.org/html/2607.27982
- https://arxiv.org/abs/2604.20539
- https://armo-omnirig.github.io
- https://arxiv.org/abs/2506.11430
- https://raw.githubusercontent.com/yfde/Anymate/main/README.md
- https://github.com/c8241998/HumanRig
- https://arxiv.org/html/2605.13129
- https://arxiv.org/abs/2604.08746
- https://github.com/zhan-xu/RigNet
- https://github.com/pKrime/brignet
- https://arxiv.org/html/2509.12815v1
- https://discuss.pytorch.org/t/nvidia-geforce-rtx-5090-with-cuda-capability-sm-120-is-not-compatible-with-the-current-pytorch-installation/216518

Tools and services
- https://lucky3d.fr/auto-rig-pro/doc/auto_rig.html
- https://www.lucky3d.fr/auto-rig-pro/doc/remap_doc.html
- https://superhivemarket.com/products/auto-rig-pro
- https://superhivemarket.com/products/auto-rig-pro/versions
- https://superhivemarket.com/products/auto-rig-pro-quick-rig
- https://superhivemarket.com/products/swayrig/docs
- https://superhivemarket.com/products/swayrig/ratings
- https://80.lv/articles/this-free-blender-tool-makes-hair-rigging-easier
- https://extensions.blender.org/add-ons/hair-bone-generator/
- https://booth.pm/en/items/8575041
- https://superhivemarket.com/products/groomforge
- https://soupday.github.io/cc_blender_tools/spring-bones.html
- https://github.com/soupday/cc_blender_tools/releases
- https://www.strayspark.studio/blog/ai-auto-rigging-showdown-2026-tripo-meshy-cascadeur-mixamo
- https://community.adobe.com/questions-696/mixamo-rigging-not-rig-properly-589430
- https://community.adobe.com/questions-696/another-please-place-all-markers-on-the-character-problem-589297
- https://community.adobe.com/questions-696/mixamo-is-not-end-of-life-it-s-broken-and-fixable-589870
- https://community.adobe.com/questions-696/mixamo-add-on-does-not-work-in-5-0-1614894
- https://github.com/scottpetrovic/mesh2motion-app
- https://mesh2motion.org
- https://actorcore.reallusion.com/static/includes/template/accurig-auto-setup-version-history.html
- https://www.reallusion.com/FeedBackTracker/Issue/CC5-Please-allow-us-to-add-bones-to-the-accuRIG
- https://www.reallusion.com/FeedBackTracker/Issue/Accurig-screws-up-bones-in-imported-Unreal-skeleton
- https://www.reallusion.com/Character-Creator/auto-rig.html
- https://forum.reallusion.com/PrintTopic525434.aspx
- https://docs.meshy.ai/api/rigging
- https://docs.meshy.ai/en/webapp/guides/3d-model/rigging
- https://docs.meshy.ai/en/webapp/pricing
- https://developers.tripo3d.com/en/models/rig
- https://www.tencentcloud.com/document/api/1284/79641
- https://fal.ai/models/hyper3d/rigging/llms.txt
- https://www.cgchannel.com/?p=150924
- https://www.sidefx.com/docs/houdini/character/kinefx/index.html
- https://www.sidefx.com/docs/houdini/character/kinefx/capture.html
- https://www.sidefx.com/docs/houdini/character/kinefx/autorigbuilder.html
- https://www.sidefx.com/docs/houdini/vellum/index.html
- https://cascadeur.com/help/quick_rigging_tool
- https://cascadeur.com/plans
- https://docs.blender.org/manual/de/dev/addons/rigify/rig_types/skin.html
- https://studio.blender.org/training/blender-studio-rigging-tools/cloudrig-rig-type-cloud_chain/
- https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes
- https://pafuhana1213.github.io/KawaiiPhysics-Portal/en/

Skin weights
- https://docs.blender.org/manual/en/latest/animation/armatures/skinning/parenting.html
- https://docs.blender.org/manual/en/dev/sculpt_paint/weight_paint/editing.html
- https://docs.blender.org/manual/en/latest/modeling/meshes/editing/mesh/cleanup.html
- https://projects.blender.org/blender/blender/issues/45493
- https://projects.blender.org/blender/blender/issues/84609
- https://archive.blender.org/lists/bf-committers/2013-September/041737.html
- https://developer.blender.org/T84419
- https://projects.blender.org/blender/blender/issues/78916
- https://superhivemarket.com/products/zipmerge
- https://superhivemarket.com/products/adaptive-auto-skinning
- https://jessyleite.dev/posts/autoskin-faq/
- https://superhivemarket.com/products/voxel-heat-diffuse-skinning
- https://superhivemarket.com/products/voxel-heat-diffuse-skinning/faq
- https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Commands/geomBind.html
- https://help.autodesk.com/cloudhelp/2022/ENU/Maya-CharacterAnimation/files/GUID-5EFDB81B-E332-4D6C-B1BB-0B989AD2F2C7.htm
- https://www.dgp.toronto.edu/~rinat/projects/RobustSkinWeightsTransfer/preprint.pdf
- https://github.com/rin-23/RobustSkinWeightsTransferCode/issues/3
- https://github.com/rin-23/RobustSkinWeightsTransferCode/issues/4
- https://jinxxy.com/SentFromSpaceVR/robust-weight-transfer
- https://github.com/sentfromspacevr/robust-weight-transfer
- https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html
- https://arxiv.org/html/2506.14714v2
- https://arxiv.org/html/2406.00238v2
- https://superhivemarket.com/products/weight-forge-pro-voxel-skinning-clothing-weight-transfer
- https://superhivemarket.com/products/smartweight-smarter-skin-weights/docs
- https://mitsuaki0321.github.io/maya-fake-tools/en/rig/robust_weight_transfer.html
- https://is.mpg.de/uploads/publication_attachment/attachment/695/SkiRT_main_paper.pdf
- https://arxiv.org/html/2411.19942v2

Secondary motion
- https://docs.blender.org/manual/en/latest/physics/cloth/introduction.html
- https://docs.blender.org/manual/en/5.2/physics/cloth/introduction.html
- https://docs.blender.org/manual/en/dev/physics/cloth/examples.html
- https://docs.blender.org/manual/en/dev/physics/cloth/settings/shape.html
- https://blenderartists.org/t/creating-a-skirt-rig-with-cloth-sim-getting-freaky-results-when-moving-leg/701618
- https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/surface_deform.html
- https://docs.blender.org/manual/en/dev/modeling/modifiers/deform/mesh_deform.html
- https://studio.blender.org/blog/blenrig-4-things-you-should-know-about-mesh-deform
- https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/cloth_dynamics.html
- https://docs.blender.org/manual/en/5.2/modeling/geometry_nodes/simulation/hair_dynamics.html
- https://docs.blender.org/manual/en/latest/animation/armatures/bones/properties/bendy_bones.html
- https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/corrective_smooth.html
- https://docs.blender.org/manual/en/latest/animation/constraints/tracking/spline_ik.html
- https://extensions.blender.org/add-ons/wiggle-2/
- https://extensions.blender.org/add-ons/wiggle-2/versions/
- https://extensions.blender.org/add-ons/wiggle-bones/
- https://extensions.blender.org/add-ons/jiggle-physics/
- https://github.com/shteeve3d/blender-wiggle-2
- https://api.github.com/repos/shteeve3d/blender-wiggle-2/releases
- https://github.com/artellblender/springbones
- https://superhivemarket.com/products/springfx/docs
- https://superhivemarket.com/products/easy-rigid-body-onion365/docs
- https://superhivemarket.com/products/easy-rigid-body-onion365
- https://superhivemarket.com/products/novabone-dynamics
- https://superhivemarket.com/products/bonedynamics/faq
- https://blenderartists.org/t/quick-bone-phys-easy-bone-physics-for-blender/1653541
- https://oimoyu.github.io/blender_bonex_document/en/introduction.html
- https://80.lv/articles/here-s-how-to-simulate-a-lifelike-3d-skirt-in-blender
- https://superhivemarket.com/products/spring-physics/docs
- https://superhivemarket.com/products/bonebake/docs
- https://blendermarket.com/products/blender-dembones
- https://github.com/MMD-Blender/blender_mmd_tools
- https://extensions.blender.org/add-ons/vrm/
- https://www.github.com/Meringue-Rouge/VRM-Spacing-Animation-Baking
- https://superhivemarket.com/products/hairflow
- https://superhivemarket.com/products/blender-pro-hair-suite-addon/docs
- https://github.com/Dolorousrtur/HOOD
- https://arxiv.org/html/2605.20460
- https://arxiv.org/abs/2610.40599
- https://magicasoft.jp/en/mc2_bonecloth_mesh/
- https://creators.vrchat.com/common-components/physbones
- https://github.com/pafuhana1213/KawaiiPhysics/wiki/Tutorial-Skirt-en
- https://blenderartists.org/t/make-skirt-rig-react-to-leg-movement/1563573
- https://devforum.roblox.com/t/smartbone-2-simulated-physics-and-collision-solution-for-bones/2728928?page=4

Poses and retargeting
- https://superhivemarket.com/products/retargetkit/docs
- https://extensions.blender.org/add-ons/retarget/
- https://extensions.blender.org/add-ons/humanoid-remap-studio/
- https://github.com/Rokoko/rokoko-studio-live-blender
- https://github.com/pKrime/Expy-Kit
- https://github.com/nkeeline/Keemap-Blender-Rig-ReTargeting-Addon
- https://developer.blender.org/docs/release_notes/5.2/animation_rigging/
- https://mocap.cs.cmu.edu/faqs.php
- https://community.adobe.com/t5/mixamo-discussions/mixamo-faq-licensing-royalties-ownership-eula-and-tos/td-p/13234775
- https://community.adobe.com/t5/mixamo-discussions/mixamo-license-for-machine-learning-datasets/m-p/14736249
- https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html
- https://amass.is.tue.mpg.de/license.html
- https://github.com/IDEA-Research/Motion-X
- https://is.mpg.de/code/smpl-x-for-blender-and-unity
- https://smpl-x.is.tue.mpg.de/modellicense.html
- https://huggingface.co/datasets/bones-studio/seed
- https://rokoko.com/pricing/
- https://www.cgchannel.com/2026/09/download-130-free-fbx-mocap-moves-from-anderson-rohr/
- https://actorcore.reallusion.com/motion/free
- https://github.com/nv-tlabs/kimodo
- https://huggingface.co/nvidia/Kimodo-SOMA-SEED-v1.1
- https://huggingface.co/nvidia/Kimodo-SMPLX-RP-v1
- https://github.com/AnimoFlow/comfyui-animoflow
- https://github.com/Tencent-Hunyuan/HY-Motion-1.0
- https://github.com/GuyTevet/motion-diffusion-model
- https://github.com/anytop2025/anytop
- https://www.cgchannel.com/2026/04/rokoko-create-generates-full-body-animations-for-free/
- https://uthana.com/terms
- https://deepmotion.com/doc/saymotion
- https://github.com/toyxyz/toyxyz_RGBMocap
- https://github.com/facebookresearch/sam-3d-body
- https://raw.githubusercontent.com/facebookresearch/sam-3d-body/main/LICENSE
- https://docs.comfy.org/tutorials/utility/sam3d-body.md
- https://github.com/yufu-wang/PromptHMR
- https://raw.githubusercontent.com/yufu-wang/PromptHMR/main/LICENSE
- https://huggingface.co/spaces/naver/multi-hmr/blob/bac33d63480e549ddd799f63a7be4f28e0df07b6/Multi-HMR_License.txt
- https://camerahmr.is.tue.mpg.de
- https://arxiv.org/pdf/2108.01819

LoRA dataset practice
- https://www.digitalcreativeai.net/en/post/original-character-lora-making-a-training-image-and-caption
- https://rentry.co/lora-dataset-creation
- https://civarchive.com/articles/11814
- https://hackmd.io/@reneil1337/avatar-lora
- https://github.com/HowieDuhzit/Duhzit-Wit-Tools

Local workflows (Step 8)
- E:\Projects\comfortable-vastai\catalog\workflows\character-angles.api.json
- E:\Projects\comfortable-vastai\catalog\workflows\qwen21-edit.api.json
