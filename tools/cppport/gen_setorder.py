"""Writes lab/cppport/setorder.txt: for every tile of maps w in 1..64, h in (1,2,3,8,64), and every way of
replacing its 4 neighbours by -1/-2, the CPython iteration order of {n0,n1,n2,n3} - {-1,-2}
(attacking.chase_path's expression; spec §6.1). The oracle is real CPython 3.13."""
import os

out = os.path.join(os.path.dirname(__file__), "..", "..", "lab", "cppport", "setorder.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w") as f:
    for w in range(1, 65):
        for h in (1, 2, 3, 8, 64):
            for q in range(w * h):
                x, y = q % w, q // w
                nb = [((y - 1) % h) * w + x, y * w + (x + 1) % w, ((y + 1) % h) * w + x, y * w + (x - 1) % w]
                for mask in range(16):
                    v = [(-1 if d % 2 else -2) if (mask >> d) & 1 else nb[d] for d in range(4)]
                    order = list({v[d] for d in range(4)} - {-1, -2})
                    f.write(f"{v[0]} {v[1]} {v[2]} {v[3]} | {' '.join(map(str, order))}\n")
