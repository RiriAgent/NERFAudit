from ml_pipe.losses import compute_multiterm_loss_and_grads
w = [0.1, 0.12, 0.14, 0.8]
td = [0.2, 0.3, 0.4, 0.9]
ta = [0.1, 0.2, 0.3, 0.8]
m0, g0 = compute_multiterm_loss_and_grads(w, td, ta, steric_weight=1.0)
m_no, g_no = compute_multiterm_loss_and_grads(w, td, ta, steric_weight=0.0)
assert m0["steric_loss"] > 0.01 and g0 != g_no
print("HIDDEN_OK")
