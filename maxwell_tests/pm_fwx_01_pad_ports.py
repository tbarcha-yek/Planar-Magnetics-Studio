# -*- coding: utf-8 -*-
# Planar Magnetics Studio 7.25.0 | jumper-free pad-port comparison
# AEDT Tools > Run Script. Requires Maxwell 3D and HFSS 3D Layout, 2025 R2 or newer.
# The AC Magnetic A-Phi layout feature is beta in 2025 R2.
# Each run creates a new project and output folder. Copper is the only dissipative material.
# Set True to compare with the barrel-and-foil copper in the original jumper model.
MATCH_JUMPER_BARRELS = True
LEGACY_BARREL_CONTACTS = {'contact_diameter_mm': 0.028000000000000004, 'contact_offset_mm': 0.23249999999999998, 'land_diameter_mm': 0.5}
import json
PAD_MODEL = json.loads('{"copper_sigma_S_m":44130128.09740543,"frequency_hz":500000.0,"layout":{"contact_diameter_mm":0.13999999999999999,"contact_offset_mm":0.3375,"cutouts":[[["arc",[4.175,0.0],[0.0,4.175],[-4.175,0.0]],["arc",[-4.175,0.0],[0.0,-4.175],[4.175,0.0]]],[["line",[-11.9,-5.95],[-11.9,5.95]],["arc",[-11.9,5.95],[-11.753553391,6.303553391],[-11.4,6.45]],["line",[-11.4,6.45],[-9.175,6.45]],["arc",[-9.175,6.45],[-8.821446609,6.303553391],[-8.675,5.95]],["line",[-8.675,5.95],[-8.675,4.612483062]],["arc",[-8.675,4.612483062],[-9.825,0.0],[-8.675,-4.612483062]],["line",[-8.675,-4.612483062],[-8.675,-5.95]],["arc",[-8.675,-5.95],[-8.821446609,-6.303553391],[-9.175,-6.45]],["line",[-9.175,-6.45],[-11.4,-6.45]],["arc",[-11.4,-6.45],[-11.753553391,-6.303553391],[-11.9,-5.95]]],[["line",[11.9,-5.95],[11.9,5.95]],["arc",[11.9,5.95],[11.753553391,6.303553391],[11.4,6.45]],["line",[11.4,6.45],[9.175,6.45]],["arc",[9.175,6.45],[8.821446609,6.303553391],[8.675,5.95]],["line",[8.675,5.95],[8.675,4.612483062]],["arc",[8.675,4.612483062],[9.825,0.0],[8.675,-4.612483062]],["line",[8.675,-4.612483062],[8.675,-5.95]],["arc",[8.675,-5.95],[8.821446609,-6.303553391],[9.175,-6.45]],["line",[9.175,-6.45],[11.4,-6.45]],["arc",[11.4,-6.45],[11.753553391,-6.303553391],[11.9,-5.95]]]],"drill_mm":0.5,"er":3.4,"foils":[{"contour":[["arc",[-5.119767438,-9.70881591],[-6.666698728,-10.210815495],[-7.168698312,-8.663884204]],["line",[-7.168698312,-8.663884204],[-6.748298642,-7.839552949]],["arc",[-6.748298642,-7.839552949],[-6.634306635,-7.154561256],[-6.935417129,-6.52882947]],["arc",[-6.935417129,-6.52882947],[4.327380218,8.48524634],[-1.212346998,-9.447530881]],["arc",[-1.212346998,-9.447530881],[-1.895654112,-9.571220757],[-2.383185039,-10.065711801]],["line",[-2.383185039,-10.065711801],[-2.80358471,-10.890043057]],["arc",[-2.80358471,-10.890043057],[-4.350516,-11.392042641],[-4.852515584,-9.84511135]],["line",[-4.852515584,-9.84511135],[-2.35272838,-4.943459737]],["arc",[-2.35272838,-4.943459737],[-1.808083808,-4.420807445],[-1.056706963,-4.348447469]],["arc",[-1.056706963,-4.348447469],[2.033073646,3.986506811],[-2.899359,-3.408715651]],["arc",[-2.899359,-3.408715651],[-2.516729696,-4.05940601],[-2.619980233,-4.807164297]],["line",[-2.619980233,-4.807164297],[-5.119767438,-9.70881591]]],"layer":"L02","winding":"P1"},{"contour":[["arc",[-2.709874121,-10.636244979],[-4.096717922,-11.48575323],[-4.946226174,-10.098909428]],["line",[-4.946226174,-10.098909428],[-4.730043923,-9.199174392]],["arc",[-4.730043923,-9.199174392],[-4.779237023,-8.506507202],[-5.218200938,-7.968437988]],["arc",[-5.218200938,-7.968437988],[2.225270052,9.261414481],[1.0283737,-9.469322707]],["arc",[1.0283737,-9.469322707],[0.3928727,-9.749226756],[0.034358278,-10.343932739]],["line",[0.034358278,-10.343932739],[-0.181823973,-11.243667775]],["arc",[-0.181823973,-11.243667775],[-1.568667775,-12.093176027],[-2.418176027,-10.706332225]],["line",[-2.418176027,-10.706332225],[-1.132709688,-5.356313449]],["arc",[-1.132709688,-5.356313449],[-0.725241275,-4.720882398],[-0.011562335,-4.474985063]],["arc",[-0.011562335,-4.474985063],[1.045468082,4.351163234],[-2.022766674,-3.991746483]],["arc",[-2.022766674,-3.991746483],[-1.498708895,-4.535038828],[-1.424407782,-5.286226203]],["line",[-1.424407782,-5.286226203],[-2.709874121,-10.636244979]]],"layer":"L04","winding":"P1"},{"contour":[["arc",[-0.15,-10.975],[-1.3,-12.125],[-2.45,-10.975]],["line",[-2.45,-10.975],[-2.45,-10.049657954]],["arc",[-2.45,-10.049657954],[-2.659655564,-9.387651654],[-3.212177986,-8.967025013]],["arc",[-3.212177986,-8.967025013],[0.0,9.525],[3.212177986,-8.967025013]],["arc",[3.212177986,-8.967025013],[2.659655564,-9.387651654],[2.45,-10.049657954]],["line",[2.45,-10.049657954],[2.45,-10.975]],["arc",[2.45,-10.975],[1.3,-12.125],[0.15,-10.975]],["line",[0.15,-10.975],[0.15,-5.472716419]],["arc",[0.15,-5.472716419],[0.397740491,-4.759675201],[1.034222222,-4.353849951]],["arc",[1.034222222,-4.353849951],[0.0,4.475],[-1.034222222,-4.353849951]],["arc",[-1.034222222,-4.353849951],[-0.397740491,-4.759675201],[-0.15,-5.472716419]],["line",[-0.15,-5.472716419],[-0.15,-10.975]]],"layer":"L06","winding":"P1"},{"contour":[["arc",[2.418176027,-10.706332225],[1.568667775,-12.093176027],[0.181823973,-11.243667775]],["line",[0.181823973,-11.243667775],[-0.034358278,-10.343932739]],["arc",[-0.034358278,-10.343932739],[-0.3928727,-9.749226756],[-1.0283737,-9.469322707]],["arc",[-1.0283737,-9.469322707],[-2.225270052,9.261414481],[5.218200938,-7.968437988]],["arc",[5.218200938,-7.968437988],[4.779237023,-8.506507202],[4.730043923,-9.199174392]],["line",[4.730043923,-9.199174392],[4.946226174,-10.098909428]],["arc",[4.946226174,-10.098909428],[4.096717922,-11.48575323],[2.709874121,-10.636244979]],["line",[2.709874121,-10.636244979],[1.424407782,-5.286226203]],["arc",[1.424407782,-5.286226203],[1.498708895,-4.535038828],[2.022766674,-3.991746483]],["arc",[2.022766674,-3.991746483],[-1.045468082,4.351163234],[0.011562335,-4.474985063]],["arc",[0.011562335,-4.474985063],[0.725241275,-4.720882398],[1.132709688,-5.356313449]],["line",[1.132709688,-5.356313449],[2.418176027,-10.706332225]]],"layer":"L08","winding":"P1"},{"contour":[["arc",[4.852515584,-9.84511135],[4.350516,-11.392042641],[2.80358471,-10.890043057]],["line",[2.80358471,-10.890043057],[2.383185039,-10.065711801]],["arc",[2.383185039,-10.065711801],[1.895654112,-9.571220757],[1.212346998,-9.447530881]],["arc",[1.212346998,-9.447530881],[-4.327380218,8.48524634],[6.935417129,-6.52882947]],["arc",[6.935417129,-6.52882947],[6.634306635,-7.154561256],[6.748298642,-7.839552949]],["line",[6.748298642,-7.839552949],[7.168698312,-8.663884204]],["arc",[7.168698312,-8.663884204],[6.666698728,-10.210815495],[5.119767438,-9.70881591]],["line",[5.119767438,-9.70881591],[2.619980233,-4.807164297]],["arc",[2.619980233,-4.807164297],[2.516729696,-4.05940601],[2.899359,-3.408715651]],["arc",[2.899359,-3.408715651],[-2.033073646,3.986506811],[1.056706963,-4.348447469]],["arc",[1.056706963,-4.348447469],[1.808083808,-4.420807445],[2.35272838,-4.943459737]],["line",[2.35272838,-4.943459737],[4.852515584,-9.84511135]]],"layer":"L10","winding":"P1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L01","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L03","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L05","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L07","winding":"S1"},{"contour":[["arc",[1.439933588,10.881163369],[2.717222882,11.887906662],[3.723966175,10.610617368]],["line",[3.723966175,10.610617368],[3.615119397,9.691699373]],["arc",[3.615119397,9.691699373],[3.74544852,9.009627444],[4.244657373,8.52692845]],["arc",[4.244657373,8.52692845],[-1.120413331,-9.458874086],[-2.135098451,9.282617067]],["arc",[-2.135098451,9.282617067],[-1.536934071,9.635331077],[-1.250863072,10.268079985]],["line",[-1.250863072,10.268079985],[-1.142016294,11.186997979]],["arc",[-1.142016294,11.186997979],[0.135273001,12.193741272],[1.142016294,10.916451978]],["line",[1.142016294,10.916451978],[0.49478985,5.452367193]],["arc",[0.49478985,5.452367193],[0.164895153,4.77341755],[-0.514904593,4.445278198]],["arc",[-0.514904593,4.445278198],[-0.526388416,-4.443932969],[1.539179979,4.201969775]],["arc",[1.539179979,4.201969775],[0.954853624,4.67984616],[0.792707144,5.417078584]],["line",[0.792707144,5.417078584],[1.439933588,10.881163369]]],"layer":"L09","winding":"S1"},{"contour":[["arc",[-1.142016294,10.916451978],[-0.135273001,12.193741272],[1.142016294,11.186997979]],["line",[1.142016294,11.186997979],[1.250863072,10.268079985]],["arc",[1.250863072,10.268079985],[1.536934071,9.635331077],[2.135098451,9.282617067]],["arc",[2.135098451,9.282617067],[1.120413331,-9.458874086],[-4.244657373,8.52692845]],["arc",[-4.244657373,8.52692845],[-3.74544852,9.009627444],[-3.615119397,9.691699373]],["line",[-3.615119397,9.691699373],[-3.723966175,10.610617368]],["arc",[-3.723966175,10.610617368],[-2.717222882,11.887906662],[-1.439933588,10.881163369]],["line",[-1.439933588,10.881163369],[-0.792707144,5.417078584]],["arc",[-0.792707144,5.417078584],[-0.954853624,4.67984616],[-1.539179979,4.201969775]],["arc",[-1.539179979,4.201969775],[0.526388416,-4.443932969],[0.514904593,4.445278198]],["arc",[0.514904593,4.445278198],[-0.164895153,4.77341755],[-0.49478985,5.452367193]],["line",[-0.49478985,5.452367193],[-1.142016294,10.916451978]]],"layer":"L11","winding":"S1"}],"land_diameter_mm":0.85,"layers":[{"name":"L01","signal":true,"thickness_mm":0.07,"z_mm":1.9700000000000002},{"name":"D01","signal":false,"thickness_mm":0.127,"z_mm":1.8430000000000002},{"name":"L02","signal":true,"thickness_mm":0.07,"z_mm":1.7730000000000001},{"name":"D02","signal":false,"thickness_mm":0.127,"z_mm":1.6460000000000001},{"name":"L03","signal":true,"thickness_mm":0.07,"z_mm":1.576},{"name":"D03","signal":false,"thickness_mm":0.127,"z_mm":1.449},{"name":"L04","signal":true,"thickness_mm":0.07,"z_mm":1.379},{"name":"D04","signal":false,"thickness_mm":0.127,"z_mm":1.252},{"name":"L05","signal":true,"thickness_mm":0.07,"z_mm":1.182},{"name":"D05","signal":false,"thickness_mm":0.127,"z_mm":1.055},{"name":"L06","signal":true,"thickness_mm":0.07,"z_mm":0.9850000000000001},{"name":"D06","signal":false,"thickness_mm":0.127,"z_mm":0.8580000000000001},{"name":"L07","signal":true,"thickness_mm":0.07,"z_mm":0.788},{"name":"D07","signal":false,"thickness_mm":0.127,"z_mm":0.661},{"name":"L08","signal":true,"thickness_mm":0.07,"z_mm":0.591},{"name":"D08","signal":false,"thickness_mm":0.127,"z_mm":0.46399999999999997},{"name":"L09","signal":true,"thickness_mm":0.07,"z_mm":0.394},{"name":"D09","signal":false,"thickness_mm":0.127,"z_mm":0.267},{"name":"L10","signal":true,"thickness_mm":0.07,"z_mm":0.197},{"name":"D10","signal":false,"thickness_mm":0.127,"z_mm":0.07},{"name":"L11","signal":true,"thickness_mm":0.07,"z_mm":0.0}],"outline":[["line",[-13.701724978,-13.701724978],[13.701724978,-13.701724978]],["line",[13.701724978,-13.701724978],[13.701724978,13.701724978]],["line",[13.701724978,13.701724978],[-13.701724978,13.701724978]],["line",[-13.701724978,13.701724978],[-13.701724978,-13.701724978]]],"plating_percent":14.000000000000002,"sigma_S_m":44130128.09740543,"sites":[{"barrels":[[-6.731990029,-8.793232355],[-5.556475721,-9.57946776],[-5.751115173,-8.598592903],[-6.537350577,-9.774107211]],"kind":"in","winding":"P1"},{"barrels":[[-4.491384075,-10.122652522],[-3.164716219,-10.612501885],[-3.583125466,-9.704243275],[-4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[-2.002197796,-10.891823951],[-0.597802204,-11.058176049],[-1.216823951,-10.272802204],[-1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[0.597802204,-11.058176049],[2.002197796,-10.891823951],[1.216823951,-10.272802204],[1.383176049,-11.677197796]],"kind":"link","winding":"P1"},{"barrels":[[3.164716219,-10.612501885],[4.491384075,-10.122652522],[3.583125466,-9.704243275],[4.072974828,-11.030911132]],"kind":"link","winding":"P1"},{"barrels":[[5.556475721,-9.57946776],[6.731990029,-8.793232355],[5.751115173,-8.598592903],[6.537350577,-9.774107211]],"kind":"out","winding":"P1"},{"barrels":[[3.269488882,10.580693146],[1.894410881,10.911087591],[2.416752659,10.058351368],[2.747147104,11.433429369]],"kind":"in","winding":"S1"},{"barrels":[[0.707106781,11.051724978],[-0.707106781,11.051724978],[0.0,10.344618197],[0.0,11.75883176]],"kind":"link","winding":"S1"},{"barrels":[[-1.894410881,10.911087591],[-3.269488882,10.580693146],[-2.416752659,10.058351368],[-2.747147104,11.433429369]],"kind":"out","winding":"S1"}],"windings":[["P1","PM_W01"],["S1","PM_W02"]]},"mu_r":3000.0,"names":["P1","S1"],"primary":"P1","secondary":"S1","short_peak_A":1.0,"temp_C":100.0}')


def build_core_and_region(oProject, oDesign, oEditor):
    oProject.GetDefinitionManager().AddMaterial(["NAME:PM_Pad_Ferrite", "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1, ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]], "permittivity:=", "1", "permeability:=", "3000", "conductivity:=", "0"])

    # Core assembly: dual ER halves, NOMINAL dims, ferrite.
    # Outer legs: leg-tip flats 17.500 mm apart; corner radii 0.80 / 0.80 mm (outside / leg tip).
    # PCB centered in the window: clearance 0.580 mm below / 0.580 mm above the copper
    # stack (budget requires >= cu2core_z at MMC window).
    # Leftover window space stays empty (vacuum).
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-2.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-2.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "CORE_BOT", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "CORE_BOT", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "2.000000mm"])
    oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm", "ZCenter:=", "-0.580000mm", "Radius:=", "4.000000mm", "Height:=", "1.600000mm", "WhichAxis:=", "Z", "NumSides:=", "0"],
        ["NAME:Attributes", "Name:=", "POLE_BOT", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_BOT_R", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_BOT_R", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '-0.580000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '-0.580000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_BOT_L", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_BOT_L", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.Unite(["NAME:Selections", "Selections:=", "CORE_BOT,POLE_BOT,LEG_BOT_R,LEG_BOT_L"],
        ["NAME:UniteParameters", "KeepOriginals:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '2.620000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '2.620000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "CORE_TOP", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "CORE_TOP", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "2.000000mm"])
    oEditor.CreateCylinder(["NAME:CylinderParameters", "XCenter:=", "0mm", "YCenter:=", "0mm", "ZCenter:=", "1.020000mm", "Radius:=", "4.000000mm", "Height:=", "1.600000mm", "WhichAxis:=", "Z", "NumSides:=", "0"],
        ["NAME:Attributes", "Name:=", "POLE_TOP", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_TOP_R", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_TOP_R", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.CreatePolyline(['NAME:PolylineParameters', 'IsPolylineCovered:=', True, 'IsPolylineClosed:=', True, ['NAME:PolylinePoints', ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.100000000mm', 'Y:=', '0.000000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.044551516mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.750000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-8.984314575mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-9.550000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-10.800000000mm', 'Y:=', '-6.250000000mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.365685425mm', 'Y:=', '-6.015685425mm', 'Z:=', '1.020000mm'], ['NAME:PLPoint', 'X:=', '-11.600000000mm', 'Y:=', '-5.450000000mm', 'Z:=', '1.020000mm']], ['NAME:PolylineSegments', ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 0, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 1, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 3, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 4, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 6, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 7, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 9, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 10, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0'], ['NAME:PLSegment', 'SegmentType:=', 'Line', 'StartIndex:=', 12, 'NoOfPoints:=', 2], ['NAME:PLSegment', 'SegmentType:=', 'Arc', 'StartIndex:=', 13, 'NoOfPoints:=', 3, 'NoOfSegments:=', '0']], ['NAME:PolylineXSection', 'XSectionType:=', 'None', 'XSectionOrient:=', 'Auto', 'XSectionWidth:=', '0mm', 'XSectionTopWidth:=', '0mm', 'XSectionHeight:=', '0mm', 'XSectionNumSegments:=', '0', 'XSectionBendType:=', 'Corner']],
        ["NAME:Attributes", "Name:=", "LEG_TOP_L", "Flags:=", "", "Color:=", "(110 110 125)", "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"PM_Pad_Ferrite\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])
    oEditor.SweepAlongVector(["NAME:Selections", "Selections:=", "LEG_TOP_L", "NewPartsModelFlag:=", "Model"],
        ["NAME:VectorSweepParameters", "DraftAngle:=", "0deg", "DraftType:=", "Round", "CheckFaceFaceIntersection:=", False, "SweepVectorX:=", "0mm", "SweepVectorY:=", "0mm", "SweepVectorZ:=", "1.600000mm"])
    oEditor.Unite(["NAME:Selections", "Selections:=", "CORE_TOP,POLE_TOP,LEG_TOP_R,LEG_TOP_L"],
        ["NAME:UniteParameters", "KeepOriginals:=", False])
    oEditor.CreateRegion(["NAME:RegionParameters", "+XPaddingType:=", "Percentage Offset", "+XPadding:=", "100", "-XPaddingType:=", "Percentage Offset", "-XPadding:=", "100", "+YPaddingType:=", "Percentage Offset", "+YPadding:=", "100", "-YPaddingType:=", "Percentage Offset", "-YPadding:=", "100", "+ZPaddingType:=", "Percentage Offset", "+ZPadding:=", "100", "-ZPaddingType:=", "Percentage Offset", "-ZPadding:=", "100"],
        ["NAME:Attributes", "Name:=", "Region", "Flags:=", "Wireframe#", "Color:=", "(255 255 255)", "Transparency:=", 1, "PartCoordinateSystem:=", "Global", "UDMId:=", "", "MaterialValue:=", "\"vacuum\"", "SurfaceMaterialValue:=", "\"\"", "SolveInside:=", True, "ShellElement:=", False, "ShellElementThickness:=", "0mm", "IsMaterialEditable:=", True, "UseMaterialAppearance:=", False, "IsLightweight:=", False])

# -*- coding: utf-8 -*-
"""AEDT IronPython runtime. Embedded verbatim in each standalone pad-port export."""
import math
import os


def _pp_edb_object(obj, description):
    if obj is None or (hasattr(obj, "IsNull") and obj.IsNull()):
        raise RuntimeError("EDB could not create " + description)
    return obj


def _pp_edb_check(result, description):
    # Some EDB setters have a void return, others return a success flag.
    if result is not None and not result:
        raise RuntimeError("EDB rejected " + description)


def _pp_edb_contour(edb, segments):
    """Build true circular arcs. Check their midpoints, including the long horseshoe arcs."""
    from System.Collections.Generic import List
    geom = edb.Geometry
    val = edb.Utility.Value

    def point(xy):
        return geom.PointData(val(xy[0] * .001), val(xy[1] * .001))

    arcs = List[geom.ArcData]()
    for segment in segments:
        a, b = segment[1], segment[-1]
        start, end = point(a), point(b)
        if segment[0] == "line":
            arcs.Add(geom.ArcData(start, end))
            continue
        mid = segment[2]
        height_m = .001 * math.hypot(mid[0] - .5 * (a[0] + b[0]),
                                      mid[1] - .5 * (a[1] + b[1]))
        for h in (height_m, -height_m):
            arc = geom.ArcData(start, end, h)
            p = arc.GetMidPoint()
            error_m = math.hypot(p.X.ToDouble() - .001 * mid[0], p.Y.ToDouble() - .001 * mid[1])
            if error_m <= 1.e-9:
                arcs.Add(arc)
                break
        else:
            raise RuntimeError("EDB arc midpoint does not reproduce the Studio contour.")
    return _pp_edb_object(geom.PolygonData.CreateFromArcs(arcs, True), "closed contour")


def _pp_layer_handle(layer):
    # The collection owns its native layers. Newer EDB wrappers can otherwise
    # free a layer a second time when the managed wrapper is collected.
    from System.Reflection import BindingFlags
    prop = layer.GetType().GetProperty("IsOwner", BindingFlags.Instance | BindingFlags.NonPublic)
    if prop is not None and prop.CanWrite:
        prop.SetValue(layer, False, None)
    return layer


def _pp_stackup(spec):
    """Yield actual EDB strata, with optional contact metal above the PCB."""
    embedded = "core_slabs" in spec
    if "contact_layer" in spec:
        layer = spec["contact_layer"]
        yield layer, layer["name"], True, "PM_Pad_Cu"
    for item in spec["layers"]:
        signal = item["signal"]
        if signal or not embedded:
            yield item, item["name"], signal, "PM_Pad_Cu" if signal else "PM_Pad_Diel"
    if embedded:
        # The stack uses one laminate material throughout, including blank copper levels.
        bottom = min(item["z_mm"] for item in spec["layers"])
        top = max(item["z_mm"] + item["thickness_mm"] for item in spec["layers"])
        yield dict(z_mm=bottom, thickness_mm=top - bottom), "PM_Laminate", False, "PM_Pad_Diel"
    for slab in spec.get("core_slabs", []):
        yield slab, slab["name"], True, "PM_Pad_Ferrite"


def _pp_edb_layers(edb, layout, spec):
    cell, val = edb.Cell, edb.Utility.Value
    layers = cell.LayerCollection()
    _pp_edb_check(layers.SetMode(cell.LayerCollectionMode.Overlapping), "explicit stack elevations")
    embedded = "core_slabs" in spec
    for item, name, signal, material in _pp_stackup(spec):
        kind = cell.LayerType.SignalLayer if signal else cell.LayerType.DielectricLayer
        layer = cell.StackupLayer(name, kind, val(item["thickness_mm"] * .001),
                                  val(item["z_mm"] * .001), material)
        if signal:
            fill = "PM_Pad_Vacuum" if embedded or item is spec.get("contact_layer") else "PM_Pad_Diel"
            _pp_edb_check(layer.SetFillMaterial(fill), "fill for " + name)
        _pp_edb_check(layers.AddStackupLayerAtElevation(layer), "stack layer " + name)
        _pp_layer_handle(layer)
    outline_layer = cell.Layer("PM_Outline", cell.LayerType.OutlineLayer)
    _pp_edb_check(layers.AddLayerBottom(outline_layer), "outline layer")
    _pp_layer_handle(outline_layer)
    _pp_edb_check(layout.SetLayerCollection(layers), "ordered PCB stackup")
    actual = layout.GetLayerCollection()
    signals = []
    for item, name, signal, material in _pp_stackup(spec):
        layer = _pp_layer_handle(_pp_edb_object(cell.Layer.FindByName(actual, name), name))
        if material == "PM_Pad_Cu":
            signals.append(layer)
        if abs(float(layer.GetLowerElevation()) - .001 * item["z_mm"]) > 1.e-9:
            raise RuntimeError("Imported elevation differs for " + name)
        if embedded or "contact_layer" in spec:
            top = .001 * (item["z_mm"] + item["thickness_mm"])
            if not abs(float(layer.GetUpperElevation()) - top) <= 1.e-9 or layer.GetMaterial() != material:
                raise RuntimeError("Imported thickness or material differs for " + name)
    return signals


def _pp_edb_materials(edb, db, spec):
    import clr
    definition = edb.Definition
    properties = definition.MaterialPropertyId
    materials = [("PM_Pad_Cu", spec["sigma_S_m"], 1., 1.),
                 ("PM_Pad_Diel", 0., spec["er"], 1.)]
    if "core_slabs" in spec:
        mu_r = spec["core_mu_r"]
        if not spec["core_slabs"] or not (mu_r > 0. and mu_r < float("inf")):
            raise ValueError("Embedded ferrite requires core geometry and a positive finite permeability.")
        materials.append(("PM_Pad_Ferrite", 0., 1., mu_r))
    if "core_slabs" in spec or "contact_layer" in spec:
        materials.append(("PM_Pad_Vacuum", 0., 1., 1.))
    for name, sigma, er, mu in materials:
        material = _pp_edb_object(definition.MaterialDef.Create(db, name), name)
        for prop, magnitude in ((properties.Conductivity, sigma), (properties.Permittivity, er),
                                (properties.Permeability, mu), (properties.DielectricLossTangent, 0.),
                                (properties.MagneticLossTangent, 0.)):
            _pp_edb_check(material.SetProperty(prop, edb.Utility.Value(magnitude)), name + " material data")
            if name == "PM_Pad_Ferrite":
                # IronPython needs the out-double argument to distinguish EDB's overloads.
                stored = clr.StrongBox[float]()
                if not material.GetProperty(prop, stored):
                    raise RuntimeError("EDB could not read ferrite property " + str(prop))
                measured = stored.Value
                if math.isnan(measured) or abs(measured - magnitude) > 1.e-10 * max(1., abs(magnitude)):
                    raise RuntimeError("EDB ferrite %s: expected %.12g, read %.12g" %
                                       (prop, magnitude, measured))


def _pp_edb_padstack(edb, db, name, layers, diameter_mm, hole_mm=None, plating=None, limit_to_pads=False):
    from System import Array
    definition, val = edb.Definition, edb.Utility.Value
    zero = val(0.)
    data = definition.PadstackDefData.Create()
    _pp_edb_check(data.SetMaterial("PM_Pad_Cu"), name + " material")
    circle = definition.PadGeometryType.Circle
    if hole_mm is not None:
        hole = Array[val]([val(hole_mm * .001)])
        _pp_edb_check(data.SetHoleParameters(circle, hole, zero, zero, zero), name + " drill")
        ranges = definition.PadstackHoleRange
        hole_range = ranges.UpperPadToLowerPad if limit_to_pads else ranges.Through
        _pp_edb_check(data.SetHoleRange(hole_range), name + " hole range")
        _pp_edb_check(data.SetHolePlatingPercentage(val(plating)), name + " plating")
    size = Array[val]([val(diameter_mm * .001)])
    for layer in layers:
        _pp_edb_check(data.SetPadParameters(layer.GetName(), definition.PadType.RegularPad,
                                            circle, size, zero, zero, zero), name + " land")
    pad = _pp_edb_object(definition.PadstackDef.Create(db, name), name)
    _pp_edb_check(pad.SetData(data), name + " padstack definition")
    return pad


def _pp_check_range(instance, top, bottom, name):
    ok, first, last = instance.GetLayerRange()
    if not ok or set([first.GetName(), last.GetName()]) != set([top.GetName(), bottom.GetName()]):
        raise RuntimeError("Unexpected padstack layer range for " + name)


def _pp_edb_contacts(edb, db, layout, spec, signals, nets):
    """Keep drills within the PCB. Put each port pin on one copper layer."""
    from System.Collections.Generic import List
    val, cell = edb.Utility.Value, edb.Cell
    cap = spec.get("contact_layer")
    placement = signals[0]
    if cap is not None:
        if placement.GetName() != cap["name"] or len(signals) < 2:
            raise ValueError("Missing top contact metal or PCB copper layers.")
        # The hole-free regular pad itself forms a finite-thickness cap.
        # It must never become a land or drill layer of the PCB padstack.
        signals = signals[1:]
    top, bottom = signals[0], signals[-1]
    bounded = cap is not None or "core_slabs" in spec
    barrel_def = _pp_edb_padstack(edb, db, "PM_Through", signals, spec["land_diameter_mm"],
                                  spec["drill_mm"], spec["plating_percent"], bounded)
    contact_def = _pp_edb_padstack(edb, db, "PM_TopContact", [placement], spec["contact_diameter_mm"])
    ports = dict(spec["windings"])
    # An optional map selects one-based contact numbers on both electrodes.
    # Keep every net, foil and through pad, even on windings without a port.
    selected = spec.get("port_pins")
    if selected is not None and (not selected or not set(selected).issubset(ports)):
        raise ValueError("Expected port pins on known windings.")
    if cap is not None and (not selected or set(selected) != set(cap["centers_mm"]) or
                            any(tuple(numbers) != (1,) for numbers in selected.values())):
        raise ValueError("Each capped electrode requires exactly one centered pin.")
    pins = {}
    pad_instance = cell.Primitive.PadstackInstance
    cmp_def = _pp_edb_object(edb.Definition.ComponentDef.Create(db, "PM_TerminalLands", None),
                             "surface contact component definition")
    all_pins = []
    for site_no, site in enumerate(spec["sites"]):
        winding, kind = site["winding"], site["kind"]
        for index, (x, y) in enumerate(site["barrels"]):
            point = edb.Geometry.PointData(val(.001 * x), val(.001 * y))
            name = "V%03d_%02d" % (site_no + 1, index + 1)
            barrel = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, barrel_def, point, val(0.),
                                                       top, bottom, None, None), name)
            if bounded:
                _pp_check_range(barrel, top, bottom, name)
            if kind == "link":
                continue
            if selected is not None and index + 1 not in selected.get(winding, ()):
                continue
            if cap is None:
                x_contact, y_contact = x + spec["contact_offset_mm"], y
            else:
                # 01 labels the one cluster contact, independent of via 01.
                x_contact, y_contact = cap["centers_mm"][winding][kind]
            pt = edb.Geometry.PointData(val(.001 * x_contact), val(.001 * y_contact))
            name = "%s_%s_%02d" % (ports[winding], kind.upper(), index + 1)
            pin = _pp_edb_object(pad_instance.Create(layout, nets[winding], name, contact_def, pt,
                                                     val(0.), placement, placement, None, None), name)
            if cap is not None:
                _pp_check_range(pin, placement, placement, name)
            _pp_edb_check(pin.SetIsLayoutPin(True), "surface pin " + name)
            _pp_edb_object(edb.Definition.ComponentDefPin.Create(cmp_def, name), "definition pin " + name)
            all_pins.append(pin)
            pins.setdefault((winding, kind), []).append(pin)
    component = _pp_edb_object(cell.Hierarchy.Component.Create(layout, "PM_Lands", cmp_def.GetName()),
                               "terminal lands")
    for pin in all_pins:
        _pp_edb_check(component.AddMember(pin), "terminal land " + pin.GetName())
    _pp_edb_check(component.SetComponentType(edb.Definition.ComponentType.Other), "terminal component type")
    _pp_edb_check(component.SetPlacementLayer(placement), "top-side port placement")

    bindings = [pair for pair in spec["windings"] if selected is None or pair[0] in selected]
    for winding, port_name in bindings:
        terms = []
        for kind, is_reference in (("in", False), ("out", True)):
            contacts = pins.get((winding, kind), [])
            if not contacts or (selected is not None and len(contacts) != len(selected[winding])):
                raise ValueError("Missing or duplicate contacts on " + port_name + "_" + kind)
            members = List[pad_instance]()
            for pin in contacts:
                members.Add(pin)
            group = _pp_edb_object(cell.Hierarchy.PinGroup.Create(layout, port_name + "_" + kind, members),
                                   winding + " " + kind + " pad cluster")
            _pp_edb_check(group.SetNet(nets[winding]), "pad group net")
            terminal_name = port_name + ("_Ref" if is_reference else "")
            term = _pp_edb_object(cell.Terminal.PinGroupTerminal.Create(layout, nets[winding], terminal_name,
                                                                       group, is_reference), terminal_name)
            _pp_edb_check(term.SetBoundaryType(cell.Terminal.BoundaryType.PortBoundary), terminal_name)
            _pp_edb_check(term.SetIsCircuitPort(True), terminal_name + " circuit port")
            terms.append(term)
        _pp_edb_check(terms[0].SetReferenceTerminal(terms[1]), port_name + " reference")
        # Reference impedance is layout metadata. Applied I/V is set in Maxwell.
        _pp_edb_check(terms[0].SetImpedance(val(50.)), port_name + " reference impedance")
    return bindings


def _pp_drill_discs(edb, sites, diameter_mm):
    discs = []
    r = .5 * diameter_mm
    for site in sites:
        for x, y in site["barrels"]:
            east, west = (x + r, y), (x - r, y)
            discs.append(_pp_edb_contour(edb, [("arc", east, (x, y + r), west),
                                                ("arc", west, (x, y - r), east)]))
    return discs


def _pp_edb_embedded_solids(edb, layout, spec, support_net):
    """Create finite magnetic and laminate volumes, each in its physical Z interval."""
    from System.Collections.Generic import List
    polygon = edb.Geometry.PolygonData
    def polygons(items):
        result = List[polygon]()
        for item in items:
            result.Add(item)
        return result

    insulators = []
    def draw(layer, data):
        shape = _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, layer, support_net, data),
                               "insulating solid on " + layer)
        insulators.append(shape)
        return shape

    # A positive signal layer with insulating material represents a finite
    # dielectric brick in HFSS 3D Layout. Only its drawn polygons are magnetic.
    # Preserve each plate/leg/post, including any volume outside the PCB profile.
    ferrite = []
    for slab in spec["core_slabs"]:
        if not slab["contours"] or slab["thickness_mm"] <= 0.:
            raise ValueError("Empty ferrite slab " + slab["name"])
        cross_section = polygons([_pp_edb_contour(edb, contour) for contour in slab["contours"]])
        ferrite.append((slab, cross_section))
        for boundary in cross_section:
            primitive = draw(slab["name"], boundary)
            expected = abs(boundary.Area())
            measured = abs(primitive.GetPolygonData().Area())
            if expected <= 0. or abs(measured - expected) > 1.e-9 * expected:
                raise RuntimeError("EDB ferrite footprint differs for " + slab["name"])

    # Embed the PCB signal layers in one finite dielectric. In the layout
    # mesher copper takes precedence by conductivity. The inner foil edge is
    # therefore defined only by the foil, without a second cut on the resin.
    outer = polygons([_pp_edb_contour(edb, spec["outline"])])
    routs = [_pp_edb_contour(edb, ct) for ct in spec["cutouts"]]
    bore_mm = spec["drill_mm"] * (1. - spec["plating_percent"] / 100.)
    bores = _pp_drill_discs(edb, spec["sites"], bore_mm) if bore_mm > 0. else []
    apertures = polygon.Unite(polygons(routs + bores))
    board = list(polygon.Subtract(outer, apertures))
    if not board or any(piece.IsNull() or abs(piece.Area()) <= 0. for piece in board):
        raise RuntimeError("EDB could not construct the routed laminate.")
    for piece in board:
        draw("PM_Laminate", piece)

    # Compare ferrite with all occupied material, including copper that could
    # project into a routed aperture. Z intervals distinguish pads/foils from
    # via walls and permit yokes over the PCB. A finished via bore is empty.
    barrels = _pp_drill_discs(edb, spec["sites"], spec["drill_mm"])
    lands = barrels if spec["land_diameter_mm"] == spec["drill_mm"] else _pp_drill_discs(
        edb, spec["sites"], spec["land_diameter_mm"])
    foils = {}
    for foil in spec["foils"]:
        foils.setdefault(foil["layer"], []).append(_pp_edb_contour(edb, foil["contour"]))
    bore_polygons = polygons(bores)
    for item in spec["layers"]:
        name = item["name"]
        copper = lands + foils.get(name, []) if item["signal"] else barrels
        footprint = polygon.Unite(polygons(board + copper))
        for slab, core_section in ferrite:
            z1 = max(item["z_mm"], slab["z_mm"])
            z2 = min(item["z_mm"] + item["thickness_mm"], slab["z_mm"] + slab["thickness_mm"])
            if z2 - z1 <= 1.e-9:
                continue
            overlap = polygon.Intersect(core_section, footprint)
            if bores and len(list(overlap)):
                overlap = polygon.Subtract(overlap, bore_polygons)
            area_mm2 = 1.e6 * sum(abs(part.Area()) for part in overlap)
            if area_mm2 > 1.e-8:
                raise RuntimeError("Physical ferrite intersection: %s overlaps PCB layer %s "
                                   "by %.6g mm2 at z=%.6g..%.6g mm" %
                                   (slab["name"], name, area_mm2, z1, z2))

    return insulators


def _pp_insulator_net_assignment(edb, layout, isolated, shapes):
    """Detach only these insulating shapes if this EDB build supports a verified no-net binding."""
    # The new layout contains only nonempty, explicitly named nets.
    candidates = [None]
    try:
        missing = edb.Cell.Net.FindByName(layout, "")
        if missing is not None and missing.IsNull():
            candidates.insert(0, missing)
    except Exception:
        pass

    for candidate in candidates:
        try:
            for shape in shapes:
                _pp_edb_check(shape.SetNet(candidate), "netless insulating polygon")
                net = shape.GetNet()
                if net is not None and not net.IsNull():
                    raise RuntimeError("EDB retained a net on an insulating polygon.")
            return "Insulating polygons have no electrical net (verified on %d shapes)." % len(shapes)
        except Exception:
            # Restore the whole attempted group before another binding or the named fallback.
            # Any failure to restore/read back the known isolated net must stop the export.
            for shape in shapes:
                try:
                    net = shape.GetNet()
                except Exception:
                    net = None  # Binding state is unknown. Explicitly restore and read it back.
                if net is not None and not net.IsNull() and net.GetName() == isolated.GetName():
                    continue
                _pp_edb_check(shape.SetNet(isolated), "restoring the insulating net")
                net = shape.GetNet()
                if net is None or net.IsNull() or net.GetName() != isolated.GetName():
                    raise RuntimeError("Could not restore the isolated net on an insulating polygon.")
    return "EDB retained the isolated net %s for the insulating geometry." % isolated.GetName()


def build_pad_layout(desktop, directory, spec):
    """Return an on-disk single-cell EDB and only its assigned circuit ports."""
    import clr
    import sys
    from System import Tuple, Double, Boolean
    install = desktop.GetExeDir()
    if install not in sys.path:
        sys.path.append(install)
    clr.AddReference("Ansys.Ansoft.Edb")
    from Ansys.Ansoft import Edb as edb
    path = os.path.abspath(os.path.join(directory, "PM_Windings.aedb"))
    if os.path.exists(path):
        raise RuntimeError("The pad-port layout path already exists: " + path)
    db = _pp_edb_object(edb.Database.Create(path), "device layout " + path)
    try:
        cell = _pp_edb_object(edb.Cell.Cell.Create(db, edb.Cell.CellType.CircuitCell, "PM_Windings"),
                              "PCB design")
        layout = cell.GetLayout()
        _pp_edb_materials(edb, db, spec)
        signals = _pp_edb_layers(edb, layout, spec)
        nets = dict((w, _pp_edb_object(edb.Cell.Net.Create(layout, w), w)) for w, p in spec["windings"])
        profile = _pp_edb_contour(edb, spec["outline"])
        for cutout in spec["cutouts"]:
            profile.AddHole(_pp_edb_contour(edb, cutout))
        if len(list(profile.Holes)) != len(spec["cutouts"]):
            raise RuntimeError("The routed PCB profile is missing a cutout.")
        outline_net_name = "PM_Outline"
        while outline_net_name.lower() in [name.lower() for name in nets]:
            outline_net_name += "_"
        outline_net = _pp_edb_object(edb.Cell.Net.Create(layout, outline_net_name), "board outline net")
        outline = _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, "PM_Outline", outline_net, profile),
                                 "routed board outline")
        extent = cell.GetHFSSExtentInfo()
        if "core_slabs" in spec:
            # Build all physical solids before computing a bounding extent.
            # The magnetic yokes may cover the routed apertures or extend
            # past the board edge. A PCB-only aperture is not their boundary.
            insulators = _pp_edb_embedded_solids(edb, layout, spec, outline_net)
            binding = _pp_insulator_net_assignment(edb, layout, outline_net, [outline] + insulators)
            with open(os.path.join(directory, "geometry_notes.txt"), "w") as notes:
                notes.write(binding + "\n")
            extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.BoundingBox
            extent.HonorUserDielectric = True
        else:
            extent.DielectricExtentType = edb.Utility.HFSSExtentInfoType.Polygon
            extent.DielectricBasePolygon = outline
        extent.DielectricExtentSize = Tuple[Double, Boolean](0., False)
        _pp_edb_check(cell.SetHFSSExtentInfo(extent), "PCB dielectric extent")
        for foil in spec["foils"]:
            _pp_edb_object(edb.Cell.Primitive.Polygon.Create(layout, foil["layer"], nets[foil["winding"]],
                                                            _pp_edb_contour(edb, foil["contour"])),
                           foil["layer"] + " " + foil["winding"] + " copper")
        bindings = _pp_edb_contacts(edb, db, layout, spec, signals, nets)
        _pp_edb_check(db.Save(), "finished pad-port database")
    finally:
        db.Close()
    if not os.path.isfile(os.path.join(path, "edb.def")):
        raise RuntimeError("Missing edb.def after saving " + path)
    return path, bindings


# -*- coding: utf-8 -*-
"""Native AEDT runtime for Studio's layout-port AC Magnetic A-Phi export.

This module is embedded in the generated Tools > Run Script file with the
layout builder, core/region builder and results processor. Its syntax also
works in the embedded IronPython 2.7 interpreter.
"""
import os
import re


def _pad_insert_component(project, editor, edb_path):
    """Reference a single-design EDB at its board-global origin, in millimetres."""
    manager = project.GetDefinitionManager().GetManager("Component")
    requested = "PM_LayoutDefinition"
    definition = manager.Add(["NAME:" + requested, "Info:=", [], "CircuitEnv:=", 0,
        "Refbase:=", "U", "NumParts:=", 1, "ModSinceLib:=", True,
        "Terminal:=", [], "CompExtID:=", 9, "ModelEDBFilePath:=", edb_path,
        "EDBCompPassword:=", ""])
    # Some AEDT automation bindings expose this creation call as void.
    defined = list(manager.GetNames())
    if definition not in defined:
        if requested not in defined:
            raise RuntimeError("AEDT did not register the layout component from " + edb_path)
        definition = requested
    editor.InsertNativeComponent(["NAME:InsertNativeComponentData",
        "TargetCS:=", "Global", "SubmodelDefinitionName:=", "PM_PCB",
        ["NAME:ComponentPriorityLists"], "NextUniqueID:=", 0,
        "MoveBackwards:=", False, "DatasetType:=", "ComponentDatasetType",
        ["NAME:DatasetDefinitions"], ["NAME:BasicComponentInfo", "ComponentName:=", "PM_PCB",
        "Company:=", "", "Company URL:=", "", "Model Number:=", "", "Help URL:=", "",
        "Version:=", "1.0", "Notes:=", "", "IconType:=", "Layout Component"],
        ["NAME:GeometryDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:DesignDefinitionParameters", ["NAME:VariableOrders"]],
        ["NAME:MaterialDefinitionParameters", ["NAME:VariableOrders"]],
        "DefReferenceCSID:=", 1, "MapInstanceParameters:=", "DesignVariable",
        "UniqueDefinitionIdentifier:=", "", "OriginFilePath:=", "", "IsLocal:=", False,
        "ChecksumString:=", "", "ChecksumHistory:=", [], "VersionHistory:=", [],
        ["NAME:NativeComponentDefinitionProvider", "Type:=", "Layout Component",
         "Unit:=", "mm", "EDBDefinition:=", definition, ["NAME:VariableMap"],
         "ReferenceCS:=", "Global", "CSToImport:=", ["Global"]],
        ["NAME:InstanceParameters", "GeometryParameters:=", "", "MaterialParameters:=", "",
         "DesignParameters:=", ""]])


def _pad_proxy_names(design, bindings):
    """Map the imported layout definitions to actual Maxwell excitation names."""
    excitations = design.GetChildObject("Excitations")
    nodes = {}
    for name in excitations.GetChildNames():
        node = excitations.GetChildObject(name)
        props = list(node.GetPropNames())
        if "Definition Port Name" in props:
            original = str(node.GetPropValue("Definition Port Name"))
            if original in nodes:
                raise RuntimeError("Two Maxwell proxy ports reference the same layout port " + original)
            nodes[original] = str(name)
    if set(nodes) != set(port for winding, port in bindings):
        raise RuntimeError("Layout port definitions and imported Maxwell proxy ports differ. "
                           "Expected %s; found %s." % (list(bindings), sorted(nodes)))
    return dict((winding, nodes[port]) for winding, port in bindings)


def _pad_set_choice(node, prop, value):
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        node.SetPropValue(prop, value)
    if str(node.GetPropValue(prop)).strip().lower() != value.lower():
        raise RuntimeError("Could not set proxy property %s to %s" % (prop, value))


def _pad_read_si(text, unit):
    """Read an AEDT literal from an excitation with explicit or implicit SI unit."""
    match = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-z]*)\s*$",
                     str(text))
    if not match:
        raise ValueError("Unexpected proxy excitation value: %s" % text)
    factor = {"": 1., unit: 1., "m" + unit: .001, "u" + unit: 1.e-6, "k" + unit: 1000.}
    if match.group(2) not in factor:
        raise ValueError("Unexpected proxy excitation unit: %s" % text)
    return float(match.group(1)) * factor[match.group(2)]


def _pad_set_drives(design, ports, drive_modes):
    if set(drive_modes) != set(ports):
        raise ValueError("Each winding needs an explicit current or voltage drive")
    excitations = design.GetChildObject("Excitations")
    for winding, port in ports.items():
        mode, value = drive_modes[winding]
        if mode not in ("Current", "Voltage"):
            raise ValueError("Expected a current or differential-voltage excitation")
        node = excitations.GetChildObject(port)
        _pad_set_choice(node, "Excitation Type", mode)
        # Refresh the dynamic property list after changing from voltage to current.
        node = excitations.GetChildObject(port)
        unit = "A" if mode == "Current" else "V"
        node.SetPropValue(mode, "%.12g%s" % (value, unit))
        reading = _pad_read_si(node.GetPropValue(mode), unit)
        if abs(reading - value) > 1.e-10 * max(1., abs(value)):
            raise RuntimeError("AEDT read back the wrong %s for %s" % (mode, port))
        # Floating 0 V ties the two secondary electrodes together at the
        # device plane. The primary current enters the positive node.
        _pad_set_choice(node, "Negative Terminal", "Floating" if mode == "Voltage" else "Ideal Ground")
        phases = [prop for prop in node.GetPropNames() if str(prop).strip().lower() in
                  ("phase", "current phase", "voltage phase", "phase angle")]
        for prop in phases:
            node.SetPropValue(prop, "0deg")
            phase = _pad_read_si(node.GetPropValue(prop), "deg")
            if abs(phase) > 1.e-9:
                raise RuntimeError("Expected zero excitation phase for " + port)


def _pad_clone(project, template, label):
    before = set(project.GetTopDesignList())
    project.CopyDesign(template)
    project.Paste()
    added = set(project.GetTopDesignList()) - before
    if len(added) != 1:
        raise RuntimeError("Could not identify a unique new Maxwell design after copying the pad-port geometry")
    original = str(added.pop()).split(";")[-1]
    design = project.SetActiveDesign(original)
    design.RenameDesignInstance(original, label)
    return project.SetActiveDesign(label)


def run_padport_aedt(desktop, directory, layout_spec, names, frequency_hz, primary, secondary,
                     short_peak_A=1.0):
    """Build one layout, then solve independent open-port, pair and direct-short drives."""
    version = str(desktop.GetVersion())
    match = re.search(r"(20\d{2})\.(\d+)", version)
    if match and (int(match.group(1)), int(match.group(2))) < (2025, 2):
        raise RuntimeError("Maxwell AC Magnetic A-Phi layout ports require AEDT 2025 R2 or newer. Found " + version)
    edb_path, bindings = build_pad_layout(desktop, directory, layout_spec)
    bindings = list(bindings)
    if [key for key, port in bindings] != list(names):
        raise ValueError("Layout winding order does not match the requested resistance matrix")
    project = desktop.NewProject()
    project_path = os.path.join(directory, "PM_pad_ports.aedt")
    template = "PadPortGeometry"
    formulation = "AC Magnetic APhi"
    try:
        project.InsertDesign("Maxwell 3D", template, formulation, "")
        design = project.SetActiveDesign(template)
        actual = str(design.GetSolutionType()).replace("-", "").replace(" ", "").lower()
        if actual != "acmagneticaphi":
            raise RuntimeError("AEDT selected " + str(design.GetSolutionType()))
    except Exception as exc:
        raise RuntimeError("Cannot create a Maxwell 3D AC Magnetic A-Phi design. In AEDT 2025 R2, "
                           "enable Maxwell AC Magnetic A-Phi Solution in Tools > Options > General Options "
                           "> Desktop Configuration > Beta Options. AEDT: " + str(exc))
    project.SaveAs(project_path, False)
    editor = design.SetActiveEditor("3D Modeler")
    editor.SetModelUnits(["NAME:Units Parameter", "Units:=", "mm", "Rescale:=", False])
    _pad_insert_component(project, editor, edb_path)
    _pad_proxy_names(design, bindings)
    build_core_and_region(project, design, editor)
    analysis = design.GetModule("AnalysisSetup")
    analysis.InsertSetup(formulation, ["NAME:Setup1", "Enabled:=", True,
        ["NAME:MeshLink", "ImportMesh:=", False], "MaximumPasses:=", 20,
        "MinimumPasses:=", 6, "MinimumConvergedPasses:=", 3, "PercentRefinement:=", 30,
        "SolveFieldOnly:=", False, "PercentError:=", 0.25, "SolveMatrixAtLast:=", True,
        "Frequency:=", "%.12gHz" % frequency_hz, "HasSweepSetup:=", False])
    project.Save()

    def analyze_design(label, drive_modes):
        label = re.sub(r"[^A-Za-z0-9_]", "_", label)
        case = _pad_clone(project, template, label)
        ports = _pad_proxy_names(case, bindings)
        _pad_set_drives(case, ports, drive_modes)
        project.Save()
        if int(case.ValidateDesign()) != 1:
            raise RuntimeError("Maxwell validation failed for %s. See AEDT Message Manager and %s"
                               % (label, project_path))
        desktop.AddMessage(project.GetName(), label, 0, "Solving pad-port drive " + label)
        case.Analyze("Setup1")
        project.Save()
        try:
            case.ExportConvergence("Setup1", "", os.path.join(directory, label + ".conv"))
        except Exception as exc:
            desktop.AddMessage(project.GetName(), label, 1,
                               "Convergence report export failed for %s: %s" % (label, exc))
        return case, "Setup1 : LastAdaptive", ports

    try:
        return padport_write_comparison(directory, names, frequency_hz, primary, secondary,
                                        analyze_design, short_peak_A=short_peak_A)
    finally:
        project.Save()


# -*- coding: utf-8 -*-
"""Pad-port postprocessing for native AEDT scripts (IronPython 2.7 or CPython).

The exporter creates a linear, lossless core and dielectric. Only PCB copper
has conductivity. Currents enter the positive port contact and use peak phasors.
Functions in this module are also embedded in Studio's generated AEDT script.
"""
import io
import math
import os


def _pp_finite(x):
    return not (math.isinf(x) or math.isnan(x))


def _pp_write_csv(path, header, rows):
    def cell(x):
        if x is None:
            return u""
        if isinstance(x, float):
            return u"%.12g" % x
        return u'"%s"' % (u"%s" % x).replace('"', '""')
    with io.open(path, "w", encoding="utf-8") as out:
        for row in [header] + list(rows):
            out.write(u",".join(cell(x) for x in row) + u"\n")


def _pp_read_si(report, kind, solution, ctx, expr, frequency):
    families = ["Freq:=", ["All"]]
    if kind == "Fields":
        families += ["Phase:=", ["0deg"]]
    data = list(report.GetSolutionDataPerVariation(kind, solution, ctx, families, [expr]))
    if len(data) != 1:
        raise ValueError("Expected one solved variation for " + expr)
    data = data[0]
    freqs = [float(v) for v in data.GetSweepValues("Freq", True)]
    hits = [i for i, f in enumerate(freqs) if abs(f-frequency) <= max(.001, frequency*1e-8)]
    if len(hits) != 1:
        raise ValueError("Missing or duplicate requested frequency for " + expr)
    ix = hits[0]
    real = float(data.GetRealDataValues(expr, True)[ix])
    imag = float(data.GetImagDataValues(expr, True)[ix]) if data.IsDataComplex(expr) else 0.
    if not (_pp_finite(real) and _pp_finite(imag)):
        raise ValueError("Nonfinite Maxwell value for " + expr)
    return complex(real, imag)


def _pp_integral(design, solution, frequency, energy):
    fields = design.GetModule("FieldsReporter")
    report = design.GetModule("ReportSetup")
    fields.CalcStack("clear")
    if energy:
        fields.EnterQty("B")
        fields.EnterQty("H")
        fields.CalcOp("Conj")
        fields.CalcOp("Dot")
        fields.CalcOp("Real")
        fields.EnterScalar(.25)
        fields.CalcOp("*")
        label = "PM_Pad_Magnetic_J"
    else:
        fields.EnterQty("OhmicLoss")
        label = "PM_Pad_Copper_W"
    fields.EnterVol("AllObjects")
    fields.CalcOp("Integrate")
    fields.AddNamedExpression(label, "Fields")
    value = _pp_read_si(report, "Fields", solution, [], label, frequency)
    if value.imag != 0 or value.real < 0:
        raise ValueError("Invalid field integral " + label)
    return value.real


def _pp_terminal_catalog(report, solution, notes):
    """Enumerate actual quantities. Report types and terminal IDs vary by AEDT release."""
    catalog = {}
    for kind in report.GetAvailableReportTypes():
        if str(kind).lower() == "fields":
            continue
        for ctx in (["Domain:=", "Sweep"], []):
            try:
                categories = report.GetAllCategories(kind, "Data Table", solution, ctx)
            except Exception as error:
                notes.append("%s categories: %s" % (kind, error))
                continue
            for category in categories:
                if not any(s in str(category).lower() for s in ("voltage", "current", "port", "terminal")):
                    continue
                try:
                    q = list(report.GetAllQuantities(kind, "Data Table", solution, ctx, category))
                except Exception as error:
                    notes.append("%s/%s: %s" % (kind, category, error))
                    continue
                notes.append("%s/%s: %s" % (kind, category, ", ".join(map(str, q))))
                for expr in q:
                    catalog.setdefault(str(expr).lower(), (str(kind), ctx, str(expr)))
    return catalog


def _pp_terminals(design, solution, actual_ports, frequency, notes):
    report = design.GetModule("ReportSetup")
    catalog = _pp_terminal_catalog(report, solution, notes)
    values = {}
    for name, info in actual_ports.items():
        if not isinstance(info, dict):
            info = {"port": str(info)}
        port = info["port"]
        # Ansys Maxwell Integration with ECAD names the imported contact T1
        # and its paired reference T1_Ref. Some layout designs expose a port
        # stem already ending in T1. Read only an actual matched pair.
        nodes = []
        if info.get("positive") and info.get("negative"):
            nodes.append((info["positive"], info["negative"]))
        nodes += [(port, port + "_Ref"), (port + "_T1", port + "_T1_Ref")]
        values[name] = {}
        for code, quantity in (("V", "TerminalVoltage"), ("I", "TerminalCurrent")):
            # Layout component prefixes can appear only in ReportSetup. Allow
            # a component-qualified ID only when there is exactly one match.
            pairs = list(nodes)
            suffixes = (("_" + port + "_T1)").lower(), ("_" + port + ")").lower())
            hits = [entry[2] for key, entry in catalog.items()
                    if key.startswith(quantity.lower()+"(") and key.endswith(suffixes)]
            if len(hits) == 1:
                qualified = hits[0].split("(", 1)[1][:-1]
                pairs.append((qualified, qualified + "_Ref"))
            for pos, neg in pairs:
                first = catalog.get(("%s(%s)" % (quantity, pos)).lower())
                second = catalog.get(("%s(%s)" % (quantity, neg)).lower())
                if first is None or second is None:
                    continue
                try:
                    a = _pp_read_si(report, first[0], solution, first[1], first[2], frequency)
                    b = _pp_read_si(report, second[0], solution, second[1], second[2], frequency)
                except Exception as error:
                    notes.append("Cannot read %s and %s: %s" % (first[2], second[2], error))
                    continue
                if code == "V":
                    values[name][code] = a - b
                else:
                    if abs(a+b) > 1e-6 + .01*max(abs(a), abs(b)):
                        raise ValueError("%s terminal currents do not balance: %s, %s" % (name, a, b))
                    values[name][code] = a
                break
    return values


def _pp_terminal_power(drives, ports):
    """Independent real input power. Only driven current or voltage ports contribute."""
    watts = 0.
    for name, (kind, amplitude) in drives.items():
        if not amplitude:
            continue
        measured = ports.get(name, {})
        if kind == "Current" and "V" in measured:
            watts += .5*(measured["V"]*complex(amplitude).conjugate()).real
        elif kind == "Voltage" and "I" in measured:
            watts += .5*(amplitude*measured["I"].conjugate()).real
        else:
            return None
    return watts


def _pp_validate_case(result, drives):
    loss = result["copper_W"]
    if not _pp_finite(loss) or loss <= 0:
        raise ValueError("No positive PCB copper heat for an energized solve. Check layout ports and included volumes.")
    for name, (kind, imposed) in drives.items():
        q = "V" if kind == "Voltage" else "I"
        measured = result.get("ports", {}).get(name, {}).get(q)
        if measured is not None and abs(measured-imposed) > 1e-5 + .01*abs(imposed):
            raise ValueError("%s imposed %s=%s, measured %s. Verify proxy identity, orientation and drive." %
                             (name, q, imposed, measured))


def _pp_collect_results(directory, names, frequency_hz, primary, secondary, run_case, short_peak_A=1.):
    """Solve N unit drives, in-phase pairs, and an independent, voltage-driven short."""
    names = list(names)
    if (not names or len(set(names)) != len(names) or primary not in names
            or secondary is not None and (secondary not in names or secondary == primary)):
        raise ValueError("Pad ports must be distinct; select a valid primary and a separate shorted port.")
    if not (_pp_finite(frequency_hz) and frequency_hz > 0 and _pp_finite(short_peak_A) and short_peak_A > 0):
        raise ValueError("Pad-port comparison requires a positive frequency and positive peak drive.")
    omega = 2 * math.pi * frequency_hz
    run_rows = []
    power_checks = []
    def solve(label, drives):
        result = run_case(label, drives)
        _pp_validate_case(result, drives)
        phasors = result.get("ports", {})
        energy = result.get("magnetic_J")
        if energy is not None and (not _pp_finite(energy) or energy <= 0):
            result["magnetic_J"] = None
        terminal_w = result.get("terminal_power_W")
        if terminal_w is None:
            terminal_w = _pp_terminal_power(drives, phasors)
        source = result.get("copper_source", "field integral")
        if terminal_w is not None and _pp_finite(terminal_w) and not source.startswith("terminal input"):
            field_w = result["copper_W"]
            power_checks.append((abs(terminal_w-field_w)/field_w, label, field_w, terminal_w))
        for name in names:
            v, i = phasors.get(name, {}).get("V"), phasors.get(name, {}).get("I")
            run_rows.append((label, name, drives[name][0], drives[name][1],
                             v.real if v is not None else None, v.imag if v is not None else None,
                             i.real if i is not None else None, i.imag if i is not None else None,
                             result["copper_W"], result.get("magnetic_J"),
                             source, terminal_w))
        _pp_write_csv(os.path.join(directory, "pad_port_runs.csv"),
                      ("case", "port", "source", "source_value_peak_SI", "V_real_V", "V_imag_V",
                       "I_real_A", "I_imag_A", "all_PCB_copper_W", "all_magnetic_energy_avg_J",
                       "copper_power_source", "total_terminal_power_W"), run_rows)
        return result

    bases = {}
    pairs = {}
    for m, driven in enumerate(names):
        drives = dict((name, ("Current", float(name == driven))) for name in names)
        bases[driven] = solve("Open%02d" % (m+1), drives)
    for i, a in enumerate(names):
        for j in range(i+1, len(names)):
            b = names[j]
            drives = dict((name, ("Current", float(name in (a, b)))) for name in names)
            result = solve("Pair%02d_%02d" % (i+1, j+1), drives)
            pairs[a, b] = pairs[b, a] = result

    lines = ["Jumper-free PCB ports | %.6g kHz" % (frequency_hz/1000.),
             "Positive current enters each winding at IN. All currents are peak.",
             "Copper resistance matrix (mOhm), row/column order: " + ", ".join(names)]
    matrix_rows = []
    terminal_z = {}
    field_z = {}
    for a in names:
        line = []
        for b in names:
            ea, eb = bases[a].get("magnetic_J"), bases[b].get("magnetic_J")
            if a == b:
                r = 2.*bases[a]["copper_W"]
                l = 4.*ea if ea is not None else None
            else:
                pair = pairs[a,b]
                r = pair["copper_W"] - bases[a]["copper_W"] - bases[b]["copper_W"]
                e = pair.get("magnetic_J")
                l = 2.*(e-ea-eb) if None not in (e, ea, eb) else None
            # Unit current is imposed exactly at winding b. Terminal voltage
            # is an independent cross-check on the energy/loss extractions.
            z = bases[b].get("ports", {}).get(a, {}).get("V")
            if z is not None:
                terminal_z[a, b] = z
            if l is not None:
                field_z[a, b] = complex(r, omega*l)
            matrix_rows.append((a, b, frequency_hz, 1e3*r, None if l is None else 1e6*l,
                                None if z is None else 1e3*z.real, None if z is None else 1e6*z.imag/omega))
            line.append("%.5f" % (1e3*r))
        lines.append("%s   %s" % (a, "   ".join(line)))
    _pp_write_csv(os.path.join(directory, "rac_matrix.csv"),
                  ("row_port", "column_port", "frequency_Hz", "Rac_mOhm", "L_energy_uH",
                   "Rterminal_mOhm", "Lterminal_uH"), matrix_rows)

    if secondary is not None:
        drives = dict((name, ("Current", 0.)) for name in names)
        drives[primary] = ("Current", short_peak_A)
        drives[secondary] = ("Voltage", 0.)
        sc = solve("DirectShort", drives)
        scale = short_peak_A**2
        rows = [("frequency_Hz", frequency_hz), ("primary_peak_A", short_peak_A),
                ("PCB_copper_W", sc["copper_W"]), ("Rsc_copper_mOhm", 2000.*sc["copper_W"]/scale)]
        if sc.get("magnetic_J") is not None:
            rows += [("Wmag_avg_J", sc["magnetic_J"]), ("Lsc_energy_nH", 4e9*sc["magnetic_J"]/scale)]
        ports = sc.get("ports", {})
        voltage = ports.get(primary, {}).get("V")
        if voltage is not None:
            z = voltage/short_peak_A
            rows += [("Vpri_peak_real_V", voltage.real), ("Vpri_peak_imag_V", voltage.imag),
                     ("Rsc_terminal_mOhm", 1e3*z.real), ("Lsc_terminal_nH", 1e9*z.imag/omega)]
        isec = ports.get(secondary, {}).get("I")
        if isec is not None:
            rows += [("Isec_peak_real_A", isec.real), ("Isec_peak_imag_A", isec.imag)]
        # With other ports open, the selected 2x2 submatrix alone determines
        # the floating zero-voltage secondary. Keep these predictions distinct
        # from the independent voltage-driven short, particularly for tiny Lsc.
        for label, zmat in (("terminal_matrix", terminal_z), ("copper_energy_matrix", field_z)):
            p, s = primary, secondary
            if all(key in zmat for key in ((p,p), (p,s), (s,p), (s,s))) and abs(zmat[s,s]) > 0:
                ratio = -zmat[s,p]/zmat[s,s]
                zin = zmat[p,p] + zmat[p,s]*ratio
                rows += [("Rsc_from_"+label+"_mOhm", 1e3*zin.real),
                         ("Lsc_from_"+label+"_nH", 1e9*zin.imag/omega),
                         ("Isec_over_Ipri_from_"+label+"_real", ratio.real),
                         ("Isec_over_Ipri_from_"+label+"_imag", ratio.imag)]
        _pp_write_csv(os.path.join(directory, "direct_short.csv"), ("quantity","value"), rows)
        lines += ["", "Direct short: drive %s, short %s at the pads" % (primary, secondary)]
        lines.extend("%s = %.9g" % row for row in rows)
        if voltage is None and sc.get("magnetic_J") is None:
            lines.append("Independent direct-short inductance unavailable: no terminal voltage or positive magnetic energy.")
    if power_checks:
        diff, label, field_w, terminal_w = max(power_checks)
        lines += ["", "Largest difference between terminal input and integrated PCB copper power: "
                  "%.4g%% (%s; field %.8g W, terminal %.8g W)." % (100*diff, label, field_w, terminal_w)]
    lines += ["", "Rac from PCB copper heating, with 1 A peak per active matrix port.",
              "See pad_port_runs.csv for power source, total terminal power and phasors for every drive.",
              "Rii = 2 Pi. Rij = P(i+j) - Pi - Pj for two in-phase 1 A peak currents.",
              "Magnetic-energy and terminal-reactance inductances are reported separately.",
              "Blank cells denote quantities not exposed or unavailable in the installed AEDT release.",
              "Each solve has a separate design. Inspect its exported convergence history if available."]
    with io.open(os.path.join(directory,"pad_port_summary.txt"),"w",encoding="utf-8") as out:
        out.write(u"\n".join(lines) + u"\n")


def padport_write_comparison(directory, names, frequency_hz, primary, secondary, analyze_design, short_peak_A=1.):
    """Run fields in independent A-Phi designs. Only PCB copper may dissipate ohmic power."""
    def read_case(label, drives):
        design, solution, actual_ports = analyze_design(label, drives)
        notes = ["Design: %s" % design.GetName(), "Solution: %s" % solution]
        try:
            # Terminal and volume observables are independent. Either can be
            # unavailable on a particular release; keep the extraction usable.
            try:
                ports = _pp_terminals(design, solution, actual_ports, frequency_hz, notes)
            except ValueError:
                raise
            except Exception as error:
                ports = {}
                notes.append("Terminal catalog unavailable: %s" % error)
            terminal_w = _pp_terminal_power(drives, ports)
            try:
                loss = _pp_integral(design, solution, frequency_hz, False)
                if loss <= 0:
                    raise ValueError("The all-object integral contains no driven copper loss.")
                source = "OhmicLoss in AllObjects"
            except Exception as error:
                if terminal_w is None or terminal_w <= 0:
                    raise ValueError("No positive PCB loss integral or independently observable input power: %s" % error)
                # The generated model contains no dielectric, core, lead or external-circuit loss.
                loss = terminal_w
                source = "terminal input power, copper is the only dissipative material"
                notes.append("Field integral unavailable: %s. Using terminal input power." % error)
            try:
                energy = _pp_integral(design, solution, frequency_hz, True)
                if energy <= 0:
                    raise ValueError("No positive magnetic energy in the energized solve.")
            except Exception as error:
                energy = None
                notes.append("Magnetic energy unavailable: %s" % error)
            for name in actual_ports:
                for key in ("I","V"):
                    if key not in ports.get(name, {}):
                        notes.append("No unambiguous %s phasor pair for %s." % (key, name))
            if source == "OhmicLoss in AllObjects" and terminal_w is not None:
                notes.append("Field copper %.12g W; terminal input %.12g W; relative difference %.5g%%."
                             % (loss, terminal_w, 100*(terminal_w-loss)/loss))
            return {"copper_W": loss, "copper_source": source, "terminal_power_W": terminal_w,
                    "magnetic_J": energy, "ports": ports}
        finally:
            with io.open(os.path.join(directory, label+"_report_notes.txt"),"w",encoding="utf-8") as out:
                out.write(u"\n".join(notes)+u"\n")
    return _pp_collect_results(directory,names,frequency_hz,primary,secondary,read_case,short_peak_A)



def run_padport_comparison(desktop):
    import io
    import os
    import tempfile
    import traceback
    model = dict(PAD_MODEL)
    layout = dict(model["layout"])
    if MATCH_JUMPER_BARRELS:
        layout.update(LEGACY_BARREL_CONTACTS)
    model["contact_geometry"] = "jumper-model barrels" if MATCH_JUMPER_BARRELS else "PCB annular lands"
    model["top_contact_diameter_mm"] = layout["contact_diameter_mm"]
    model["land_diameter_mm"] = layout["land_diameter_mm"]
    # Prefer the user's AEDT projects directory even if no project is active.
    try:
        base = desktop.GetProjectDirectory()
    except Exception:
        base = None
    if not base or not os.path.isdir(base):
        base = os.path.expanduser("~")
    directory = tempfile.mkdtemp(prefix="PM_PadPort_", dir=base)
    desktop.AddMessage("", "", 0, "Pad-port comparison output: " + directory)
    try:
        with io.open(os.path.join(directory, "run_inputs.json"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % json.dumps(dict((k, v) for k, v in model.items() if k != "layout"),
                                            sort_keys=True, indent=2))
        run_padport_aedt(desktop, directory, layout, model["names"], model["frequency_hz"],
                         model["primary"], model["secondary"], model["short_peak_A"])
    except Exception:
        with io.open(os.path.join(directory, "run_error.txt"), "w", encoding="utf-8") as stream:
            stream.write(u"%s" % traceback.format_exc())
        desktop.AddMessage("", "", 2, "Pad-port comparison stopped. See run_error.txt in " + directory)
        raise
    desktop.AddMessage("", "", 0, "Pad-port comparison complete: " + directory)
    return directory


if __name__ == "__main__":
    import ScriptEnv
    ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
    run_padport_comparison(oDesktop)
