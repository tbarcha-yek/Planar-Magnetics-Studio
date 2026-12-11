PM-FWX-01 | Planar Magnetics Studio 7.11.0 | Q3D layer capacitance

PM_FWX_01_settings.json contains the historical reconstruction of the platform
design. Open it with Load settings on the Coil screen. The 7.11.0 exporter
uses its stored winding order, margins and stackup.

PM_FWX_01_q3d_layers.py builds the model in Ansys Electronics Desktop.
Use Tools > Run Script and select this file. Each of the eleven copper layers
uses native circular arcs and straight lines. Check that Q3D identifies eleven
copper nets and one core net. The two core halves touch in this design.

The part uses an ER23/3.6/13 core in 3C95 with zero gap and zero bondline.
P1 has five turns. S1 has two turns with three parallel copper sheets per turn.
The copper is 2 oz and the polyimide between layers is 0.127 mm with relative
permittivity 3.4. The saved solution settings are 350 kHz and 100 degrees C.

After solving, select Results > Solution Data > Matrix > Export Matrix and
export the Maxwell capacitance matrix with its units. In Studio, use Design
review > Export > Read Q3D layer matrix with these same settings. For this
example select a floating core and floating reference.

PM_FWX_01_q3d_layers_expected_layer_matrix.txt contains the toolkit's
analytical estimate for comparison. Reading that file back gives 546.10 pF
across the primary-secondary barrier with each winding shorted. The self
capacitances are 45.72 pF for P1 and 47.46 pF for S1 with the other winding
shorted and floating. An independent field result requires a Q3D solve.
The bundled script was compiled and replayed against a recording modeler
interface. Open CASCADE independently formed eleven closed copper solids
from the emitted points and arcs. No native AEDT solve was run here.
