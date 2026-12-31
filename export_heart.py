import os, shutil, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "flower_heart.py")
OUT_MP4 = os.path.join(HERE, "heart.mp4")

# 720x870 is super crisp on phones/desktop and renders ~2.5x faster than 1080x1306
W, H = 720, 870
FRAMES = 540
FPS = 30

pictures = {}
todo = iter(range(FRAMES))
lock = threading.Lock()

def worker(first=False):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    p = subprocess.Popen(
        [sys.executable, SCRIPT, "--draw", str(W), str(H)],
        env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    if p.stdout.read(1) != b"!":
        raise RuntimeError("flower_heart.py failed to initialize. Run `python flower_heart.py` once first.")
    while True:
        with lock:
            i = next(todo, None)
        if i is None:
            p.stdin.close()
            p.wait()
            return
        p.stdin.write(f"{i}\n".encode())
        p.stdin.flush()
        size = int.from_bytes(p.stdout.read(4), "little")
        data = p.stdout.read(size)
        pictures[i] = data
        if len(pictures) % 10 == 0 or len(pictures) == FRAMES:
            print(f"Rendered {len(pictures)}/{FRAMES} frames...", flush=True)

# 1. Start first worker so heart.npz & C painter compile once if needed
print("Starting render (this uses all CPU cores)...", flush=True)
threads = []
n_workers = min(os.cpu_count() or 4, 10)
for idx in range(n_workers):
    t = threading.Thread(target=worker, args=(idx == 0,))
    t.start()
    threads.append(t)
for t in threads:
    t.join()

# 2. Stitch into a web-ready H.264 MP4
# 2. Stitch into a web-ready H.264 MP4
ffmpeg_exe = shutil.which("ffmpeg")
if not ffmpeg_exe:
    import imageio_ffmpeg
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

print("Encoding web-ready heart.mp4...", flush=True)
ff = subprocess.Popen(
    [
        ffmpeg_exe, "-y", "-v", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
        "-movflags", "+faststart", OUT_MP4
    ],
    stdin=subprocess.PIPE
)
for i in range(FRAMES):
    ff.stdin.write(pictures[i])
ff.stdin.close()
ff.wait()
print(f"Done! Saved {OUT_MP4}")