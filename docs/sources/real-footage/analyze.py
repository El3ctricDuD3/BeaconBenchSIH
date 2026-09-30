import csv
import time
import subprocess
from pathlib import Path
import json
import os

try:
    import av
except ImportError:
    pass
from PIL import Image, ImageDraw

clips = ["clip1", "clip2", "clip3", "clip4"]
rf_dir = Path(r"C:\Users\toshn\sih-2026\_rf")
out_dir = Path(r"C:\Users\toshn\sih-2026\real-footage\out")
clips_dir = Path(r"C:\Users\toshn\sih-2026\real-footage\clips")

def analyze_csv(clip):
    csv_path = rf_dir / "reporting" / "out" / f"frames_{clip}.csv"
    with open(csv_path, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    
    frames_processed = len(rows)
    locked_rows = [r for r in rows if r['locked'] == '1']
    frames_with_lock = len(locked_rows)
    lock_share = frames_with_lock / frames_processed if frames_processed > 0 else 0
    
    first_lock_time = float(locked_rows[0]['time_s']) if locked_rows else None
    
    # Hand cover near 15s.
    lock_lost_time = None
    lock_regained_time = None
    was_locked = True
    for r in rows:
        t = float(r['time_s'])
        locked = r['locked'] == '1'
        if 13 <= t <= 20: # Window for the hand cover
            if was_locked and not locked and lock_lost_time is None:
                lock_lost_time = t
            elif not was_locked and locked and lock_lost_time is not None and lock_regained_time is None:
                lock_regained_time = t
        was_locked = locked
        
    reacq_duration = lock_regained_time - lock_lost_time if lock_regained_time and lock_lost_time else None
    
    return {
        "frames_processed": frames_processed,
        "frames_with_lock": frames_with_lock,
        "lock_share": lock_share,
        "first_lock_time": first_lock_time,
        "lock_lost_time": lock_lost_time,
        "lock_regained_time": lock_regained_time,
        "reacq_duration": reacq_duration
    }, rows

def generate_overlays(clip, rows):
    clip_out_dir = out_dir / clip
    clip_out_dir.mkdir(parents=True, exist_ok=True)
    
    container = av.open(str(clips_dir / f"{clip}.mov"))
    stream = container.streams.video[0]
    
    frames_to_save = []
    
    for frame_idx, frame in enumerate(container.decode(stream)):
        if frame_idx >= len(rows):
            break
        t = float(rows[frame_idx]['time_s'])
        # Save every 2s (60 frames), and every 6 frames from 13s to 18s
        save = False
        if 13 <= t <= 18:
            if frame_idx % 6 == 0:
                save = True
        else:
            if frame_idx % 60 == 0:
                save = True
                
        if save:
            img = frame.to_image()
            draw = ImageDraw.Draw(img)
            
            r = rows[frame_idx]
            if r['locked'] == '1':
                tx = float(r['track_x_px'])
                ty = float(r['track_y_px'])
                r_size = 10
                draw.ellipse([tx-r_size, ty-r_size, tx+r_size, ty+r_size], outline="red", width=3)
                draw.line([tx-r_size-5, ty, tx+r_size+5, ty], fill="red", width=2)
                draw.line([tx, ty-r_size-5, tx, ty+r_size+5], fill="red", width=2)
                
            img_path = clip_out_dir / f"frame_{frame_idx:04d}.jpg"
            # resize for grid memory
            img.thumbnail((640, 360))
            img.save(img_path)
            frames_to_save.append(img)
            
    container.close()
    
    # Create grid
    if frames_to_save:
        cols = 5
        rows_grid = (len(frames_to_save) + cols - 1) // cols
        w, h = frames_to_save[0].size
        grid = Image.new('RGB', (cols * w, rows_grid * h))
        for i, img in enumerate(frames_to_save):
            x = (i % cols) * w
            y = (i // cols) * h
            grid.paste(img, (x, y))
        grid.save(out_dir / f"{clip}_grid.jpg")
        print(f"Saved {len(frames_to_save)} overlay frames and grid for {clip}")

report = []
for clip in clips:
    print(f"Processing {clip}...")
    start = time.time()
    res = subprocess.run(["python", "reporting/performance_log.py", "--video", str(clips_dir / f"{clip}.mov")], cwd=str(rf_dir), capture_output=True, text=True)
    wall = time.time() - start
    
    if res.returncode != 0:
        print(f"Error running {clip}: {res.stderr}")
        continue
        
    stats, rows = analyze_csv(clip)
    fps = stats["frames_processed"] / wall
    stats["processing_fps"] = fps
    
    print(f"--- {clip} Stats ---")
    for k, v in stats.items():
        print(f"{k}: {v}")
        
    generate_overlays(clip, rows)
    
    report.append({
        "clip": clip,
        "stats": stats
    })
    
with open(out_dir / "stats.json", "w") as f:
    json.dump(report, f, indent=2)

