# test_syntax.py
# Teste le syntax_checker avec les 3 fichiers XML d'exemple
# anfang sprint 3
from analyzer.parser import parse_xml
from analyzer.syntax_checker import check_syntax

# Exercice simulé – comme si le prof avait défini ces critères
exercise = {
    "required_classes":    '["Student", "Kurs"]',
    "required_attributes": '["matrikelnummer"]',
    "required_relations":  '[]',
}

# ── Test 1 : modèle correct → passed: True
with open("examples/correct_model.xml", "r") as f:
    parsed = parse_xml(f.read())

result = check_syntax(parsed, exercise)
print("=== Test 1 – correct_model ===")
print("passed  :", result["passed"])
print("erreurs :", result["error_count"])
print("warnings:", result["warning_count"])
print()

# ── Test 2 : modèle partiel → erreurs attendues
with open("examples/partial_model.xml", "r") as f:
    parsed2 = parse_xml(f.read())

result2 = check_syntax(parsed2, exercise)
print("=== Test 2 – partial_model ===")
print("passed  :", result2["passed"])
print("erreurs :", result2["error_count"])
for e in result2["errors"]:
    print(f"  ✗ [{e['rule']}] {e['message']}")
print()

# ── Test 3 : modèle faux → plusieurs erreurs
with open("examples/wrong_model.xml", "r") as f:
    parsed3 = parse_xml(f.read())

result3 = check_syntax(parsed3, exercise)
print("=== Test 3 – wrong_model ===")
print("passed  :", result3["passed"])
print("erreurs :", result3["error_count"])
for e in result3["errors"]:
    print(f"  ✗ [{e['rule']}] {e['message']}")
    #ende sprint 3