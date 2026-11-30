"""Render frames of the video scene with the Omniverse RTX path tracer. Runs inside Kit:

    python -m omni.kit_app video/render.kit --no-window --exec video/render_frames.py \
        --/hackallax/stage=<scene.usda> --/hackallax/out=<folder> [--/hackallax/first=0 --/hackallax/last=10]

Settings (all under /hackallax):
    stage       USD file to open
    out         folder for frame_#####.png (sub-frames: frame_#####_s#.png)
    first,last  frame range, inclusive (default: the stage's range)
    frames      comma-separated list of frames to render instead of a range
    step        render every n-th frame (default 1)
    spp         path-tracing samples per pixel per frame (default 64)
    width,height  default 1920 x 1080
    camera      camera prim path (default /World/Cameras/Main)
    blur        first-last-subframes (several joined with +): frames in such a range are rendered
                as that many sub-frames spread over the frame's duration, which overlay.py
                averages into motion blur
    only        "single" renders just the frames outside the blur ranges, "blur" just the ones
                inside (default "all"): the two kinds want different samples and settling
    skip        1 to leave frames that already exist on disk (resume)
Progress is appended to <out>/render.log.
"""
import asyncio
import os
import time

import carb
import omni.kit.app
import omni.timeline
import omni.usd
from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport

S = carb.settings.get_settings()


def opt(name, default):
    value = S.get("/hackallax/" + name)
    return default if value is None else value


async def main():
    app = omni.kit.app.get_app()
    out = str(opt("out", "frames"))
    os.makedirs(out, exist_ok=True)
    log_path = os.path.join(out, "render.log")
    t0 = time.time()

    def note(msg):
        with open(log_path, "a") as f:
            f.write("%7.1f s  %s\n" % (time.time() - t0, msg))

    try:
        ctx = omni.usd.get_context()
        ok, err = await ctx.open_stage_async(str(opt("stage", "")))
        if not ok:
            raise RuntimeError("could not open the stage: %s" % err)
        stage = ctx.get_stage()
        fps = stage.GetTimeCodesPerSecond()
        first, last = int(opt("first", stage.GetStartTimeCode())), int(opt("last", stage.GetEndTimeCode()))
        step, spp = int(opt("step", 1)), int(opt("spp", 64))
        width, height = int(opt("width", 1920)), int(opt("height", 1080))
        blur = [[int(x) for x in item.split("-")] for item in str(opt("blur", "")).split("+") if item.strip()]
        skip = bool(int(opt("skip", 0)))

        vp = get_active_viewport()
        vp.resolution = (width, height)
        vp.camera_path = str(opt("camera", "/World/Cameras/Main"))
        for key, value in {
            "/rtx/rendermode": "PathTracing",
            "/rtx/pathtracing/spp": spp,
            "/rtx/pathtracing/totalSpp": spp,
            "/rtx/pathtracing/maxBounces": 6,
            "/rtx/pathtracing/maxSpecularAndTransmissionBounces": 8,
            "/rtx/pathtracing/optixDenoiser/enabled": True,
            "/rtx/pathtracing/fireflyFilter/enabled": True,
            "/rtx/pathtracing/clampSpp": 0,
            "/rtx/post/aa/op": 0,
            "/rtx/post/motionblur/enabled": False,
            "/rtx/post/dof/enabled": False,
            "/rtx/post/histogram/enabled": False,                 # no auto exposure: a frame must not depend on the one before
            "/rtx/post/lensFlares/enabled": False,
            "/rtx/post/tonemap/op": int(opt("tonemap", 1)),       # 1 linear: a lit surface keeps its palette colour
            "/app/viewport/grid/enabled": False,
            "/app/viewport/outline/enabled": False,
            "/persistent/app/viewport/displayOptions": 0,
            "/rtx/hydra/subdivision/refinementLevel": 0,
        }.items():
            S.set(key, value)
        timeline = omni.timeline.get_timeline_interface()
        timeline.set_auto_update(False) if hasattr(timeline, "set_auto_update") else None
        note("stage open, %d fps, frames %d to %d step %d, %d spp, %dx%d" % (fps, first, last, step, spp, width, height))
        for _ in range(60):                                          # shaders compile, textures and geometry load
            await app.next_update_async()

        spent = [0.0, 0.0, 0.0, 0]                                   # settling, capturing, waiting for the file, updates waited

        async def shoot(time_code, path):
            ta = time.time()
            timeline.set_current_time(time_code / fps)
            for _ in range(int(opt("settle", 3))):
                await app.next_update_async()
            tb = time.time()
            cap = capture_viewport_to_file(vp, path)
            await cap.wait_for_result()
            tc = time.time()
            for _ in range(400):                                     # the file is written a little after the capture
                if os.path.exists(path):
                    break
                spent[3] += 1
                await app.next_update_async()
            spent[0] += tb - ta
            spent[1] += tc - tb
            spent[2] += time.time() - tc

        count = 0
        only = str(opt("only", "all"))
        wanted = [int(x) for x in str(opt("frames", "")).split(",") if x.strip()] or range(first, last + 1, step)
        wanted = [f for f in wanted if only == "all" or (only == "blur") == any(a <= f <= b for a, b, n in blur)]
        if wanted:                                                   # the first time set after loading does not reach
            timeline.set_current_time(wanted[0] / fps)               # every prim in three updates (point clouds lag)
            for _ in range(12):
                await app.next_update_async()
        for i, frame in enumerate(wanted):
            sub = next((int(n) for a, b, n in blur if a <= frame <= b), 1)
            t1 = time.time()
            for k in range(sub):
                name = "frame_%05d.png" % frame if sub == 1 else "frame_%05d_s%d.png" % (frame, k)
                path = os.path.join(out, name)
                if skip and os.path.exists(path) and os.path.getsize(path) > 1000:
                    continue
                await shoot(frame + k / sub, path)
                count += 1
            if count and i % 10 == 0:
                note("frame %d  (%.2f s; %d images so far)" % (frame, time.time() - t1, count))
        for _ in range(8):                                           # let the last file reach the disk
            await app.next_update_async()
        note("finished: %d images; seconds settling %.1f, capturing %.1f, waiting for files %.1f (%d updates)" % (count, *spent))
    except Exception as e:  # noqa: BLE001
        import traceback
        note("FAILED: %s\n%s" % (e, traceback.format_exc()))
    finally:
        app.post_quit(0)


asyncio.ensure_future(main())
