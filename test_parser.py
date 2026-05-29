# test_parser.py
# Teste le parser avec les 3 fichiers XML d'exemple
#anfang sprint 2
from analyzer.parser import parse_xml

# ── Test 1 : modèle correct
with open("examples/correct_model.xml", "r") as f:
    xml = f.read()

result = parse_xml(xml)
print("=== Test 1 – correct_model ===")
print("model_type :", result["model_type"])
print("nodes      :", result["metadata"]["node_count"])
print("edges      :", result["metadata"]["edge_count"])
print()

# ── Test 2 : XML cassé
result2 = parse_xml("<model><nodes><node id='1'")
print("=== Test 2 – XML cassé ===")
print("erreur :", result2.get("error"))
print()

# ── Test 3 : modèle partiel
with open("examples/partial_model.xml", "r") as f:
    xml3 = f.read()

result3 = parse_xml(xml3)
print("=== Test 3 – partial_model ===")
print("nodes  :", result3["metadata"]["node_count"])
print("edges  :", result3["metadata"]["edge_count"])
# Ende sprint 2