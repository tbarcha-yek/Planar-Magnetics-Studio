PM-FWX-01, one net per copper layer - sample of the Q3D export of Planar Magnetics Studio 7.9.0

PM_FWX_01_q3d_layers.py                         AEDT script: Tools > Run Script
PM_FWX_01_q3d_layers_expected_layer_matrix.txt  the toolkit's estimate of the matrix Q3D will return
PM_FWX_01_settings.json                         the design behind both: Coil > Load settings, then Continue to Design review

The design this was exported from (ER23/3.6/13, 3C95_simple, gap 0 mm, bondline 0 um, 2 oz, 0.127 mm dielectric, er 3.4):
  P1 5 T x 1, S1 2 T x 3
  layer, top to bottom: L1 S1 T1  L2 P1 T1  L3 S1 T2  L4 P1 T2  L5 S1 T1  L6 P1 T3  L7 S1 T2  L8 P1 T4  L9 S1 T1  L10 P1 T5  L11 S1 T2

The matrix of this script reduces only against this turn order: the net names carry the
winding and the turn (P1_t1_L02) and the reader checks them. The settings file is a
reconstruction of the platform part, not your released design file. For your own part,
export the script from your design in the app.

After AutoIdentifyNets the net list must show 11 copper nets plus the core (one net: the halves touch).
Solve, export the capacitance matrix (Results > Solution Data > Matrix > Export Matrix),
then: Design review > Export > Read Q3D layer matrix.

What the toolkit's own layer matrix reduces to, in pF (the LTspice network of 7.8.0):
  C_P1       P1_IN, P1_OUT      -90.763
  C_P1i_S1i  P1_IN, S1_IN       133.961
  C_P1i_S1o  P1_IN, S1_OUT      138.328
  C_P1o_S1i  P1_OUT, S1_IN      138.325
  C_P1o_S1o  P1_OUT, S1_OUT     133.960
  C_S1       S1_IN, S1_OUT      -90.762

Not run in Q3D or AEDT: the script was replayed against a stand-in for the AEDT scripting
interface, which checks what it builds and not what Q3D makes of it.
