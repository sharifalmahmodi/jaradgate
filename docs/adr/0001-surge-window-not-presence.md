# ADR 0001: Predict a 42-day surge window, not presence

Presence models already exist (SVM/RNN-MaxEnt/Prithvi) and answer the
wrong operational question. A centre needs: will this breeding cell
produce ≥500 ha of gregarious area within one hopper generation
(42 days), while treatment is still possible? Decision: label =
≥500 ha bands+hoppers+swarms in the same 1-degree cell in the next
42 days. Consequence: prevalence is high among judged cells (46.7%)
— accepted and disclosed; the gate triages active cells.
