from ml_pipe.losses import compute_multiterm_loss_and_grads
w = [0.8, 0.85, 0.9, 0.95]
td = [0.1, 0.2, 0.3, 0.4]
ta = [0.0, 0.1, 0.2, 0.3]
m1, g1 = compute_multiterm_loss_and_grads(w, td, ta, dist_weight=1.0, angle_weight=1.0, steric_weight=0.5, centroid_weight=0.25)
m0, g0 = compute_multiterm_loss_and_grads(w, td, ta, dist_weight=1.0, angle_weight=1.0, steric_weight=0.5, centroid_weight=0.0)
assert m1["dist_loss"] > 0 and m1["angle_loss"] > 0 and m1["steric_loss"] > 0 and m1["centroid_loss"] > 0
assert g1 != g0
print("HIDDEN_OK")
