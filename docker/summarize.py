"""Summarise a DynSLAM run: frames processed, instance reconstruction, map memory and the
LIDAR depth evaluation CSVs (static map vs. dynamic objects, fused map vs. input depth).

Accuracy = correct / (total - missing) per delta_max (pixels), as in DynSLAM's own
"Fusion accuracy" / "Input accuracy" printouts and the paper's Fig. 6."""
import csv, glob, os, re, sys

log, csv_dir, frames, rc = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
text = open(log, errors="replace").read()
done = [int(m) for m in re.findall(r"^\[Finished frame (\d+) in", text, re.M)]
times = sorted(int(m) for m in re.findall(r"^\[Finished frame \d+ in (\d+)ms", text, re.M))
n_done = max(done) if done else 0
closed = "Closing as instructed" in text or "instructed to shut down" in text
print(f"[demo] frames processed: {n_done}/{frames}"
      + (f", median {times[len(times)//2]} ms/frame on GPU" if times else ""))
n_inst = len(re.findall(r"Starting to reconstruct instance with ID", text))
cls = re.findall(r"-> (Static|Dynamic) object", text)
print(f"[demo] instance tracks classified: {cls.count('Dynamic')} dynamic, {cls.count('Static')} static; "
      f"instances reconstructed in their own volumes: {n_inst}")
if rc != 0:
    print(f"[demo] WARNING: DynSLAMGUI exited with code {rc}"
          + (" during teardown, after all frames were processed (known upstream shutdown bug)" if closed else ""))

files = sorted(glob.glob(os.path.join(csv_dir, "*.csv")))
def rows_of(suffix):
    c = [f for f in files if f.endswith(suffix)]
    return list(csv.DictReader(open(c[0]))) if c else []

mem = rows_of("-memory.csv")
if mem:
    last = mem[-1]
    print(f"[demo] static map memory after frame {last['frame_id']}: {int(last['memory_usage_bytes'])/2**20:.1f} MiB, "
          f"saved by voxel decay: {int(last['saved_memory_cum_bytes'])/2**20:.1f} MiB")

def summarise(rows, label):
    if not rows:
        print(f"[demo] {label}: no rows"); return {}
    deltas = []
    for col in rows[0]:
        m = re.match(r"fusion-correct-(.+)$", col)
        if m: deltas.append(m.group(1))
    deltas.sort(key=lambda d: (float(d.split("-")[0]), d))
    res = {}
    print(f"[demo] {label}: {len(rows)} evaluated frames vs. Velodyne ground truth")
    for d in deltas:
        acc = {}
        for kind in ("fusion", "input"):
            tot = sum(int(r[f"{kind}-total-{d}"]) for r in rows)
            mis = sum(int(r[f"{kind}-missing-{d}"]) for r in rows)
            cor = sum(int(r[f"{kind}-correct-{d}"]) for r in rows)
            acc[kind] = cor / max(tot - mis, 1)
            acc[kind + "_n"] = tot - mis
        res[d] = acc
        print(f"         delta_max={d:>10} px: fused-map accuracy {acc['fusion']*100:5.1f}%"
              f" | input DispNet accuracy {acc['input']*100:5.1f}%  ({acc['fusion_n']} LIDAR px)")
    return res

static = summarise(rows_of("-static-depth-result.csv"), "static map")
summarise(rows_of("-dynamic-depth-result.csv"), "dynamic objects")
unified = rows_of("-unified-depth-result.csv")
if unified:
    summarise(unified, "unified")

key = "3.00-kitti" if "3.00-kitti" in static else (next(iter(static)) if static else None)
ok = (n_done >= frames and closed and key is not None
      and len(rows_of("-static-depth-result.csv")) >= frames - 1
      and static[key]["fusion"] > 0.7 and n_inst >= 1)
print(f"[demo] RESULT: {'PASS' if ok else 'FAIL'}"
      + (f" (static fused-map accuracy {static[key]['fusion']*100:.1f}% @ delta {key})" if key else ""))
sys.exit(0 if ok else 1)
