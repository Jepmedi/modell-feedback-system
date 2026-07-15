# =============================================================================
# analyzer/mxgraph_adapter.py
# Adapter für das Cell-basierte GraphDataModel-Format (mxGraph/drawio-Stil),
# wie es das Modellierungswerkzeug von Gruppe 3 exportiert.
#
# Wandelt dieses Fremdformat in das einfache <model><nodes>/<edges>-Format
# um, mit dem der Rest der Pipeline arbeitet (siehe analyzer/parser.py).
# Adapter-Pattern gemäß Pflichtenheft, Abschnitt 6 (Risiko: "XML-Format des
# Tools ändert sich" -> Massnahme: "Modularer Parser mit Adapter-Pattern").
# =============================================================================

import re
import xml.etree.ElementTree as ET

# Erkennt UML-Attributzeilen wie "+ nom: String" oder "- id : Integer".
# Führende Sichtbarkeitssymbole (+/-/#/~) werden ignoriert.
_ATTR_PATTERN = re.compile(r"^[+\-#~]?\s*(.+?)\s*:\s*(.+)$")


def is_mxgraph_format(xml_string: str) -> bool:
    """Erkennt am Root-Tag, ob es sich um das GraphDataModel-Format handelt."""
    return xml_string.strip().startswith("<GraphDataModel")


def convert_to_simple_xml(xml_string: str) -> str:
    """
    Konvertiert ein GraphDataModel-XML (Gruppe-3-Format) in das einfache
    <model><nodes>/<edges>-Format.

    Erkennungslogik:
      - Klasse       : Cell mit vertex="1" und diagramElementType="uml-class"
      - Attribut      : Cell mit diagramElementType="uml-text-label", deren
                        parent auf eine Klasse zeigt ("+ name: Typ")
      - Beziehung     : Cell mit edge="1" (source/target = Klassen-IDs)
      - Kardinalität  : Cell, deren parent auf eine Beziehung zeigt, mit
                        connectionLabelId endend auf "-card-src"/"-card-tgt"
    """
    root = ET.fromstring(xml_string.strip())
    cells = root.findall(".//Cell")

    # ── Klassen ──
    nodes_by_id = {}
    for cell in cells:
        if cell.get("vertex") == "1" and cell.get("diagramElementType") == "uml-class":
            nodes_by_id[cell.get("id")] = {
                "id":         cell.get("id"),
                "label":      cell.get("value", ""),
                "attributes": [],
            }

    # ── Attribute ──
    for cell in cells:
        if cell.get("diagramElementType") == "uml-text-label":
            node = nodes_by_id.get(cell.get("parent"))
            if node is not None:
                attr = _parse_attribute_value(cell.get("value", ""))
                if attr["name"]:
                    node["attributes"].append(attr)

    # ── Beziehungen ──
    edges_by_id = {}
    for cell in cells:
        if cell.get("edge") == "1":
            edges_by_id[cell.get("id")] = {
                "from":              cell.get("source", ""),
                "to":                cell.get("target", ""),
                "type":              cell.get("connectionType", "association"),
                "label":             cell.get("value", ""),
                "multiplicity_from": "",
                "multiplicity_to":   "",
            }

    # ── Kardinalitäten ──
    for cell in cells:
        edge = edges_by_id.get(cell.get("parent"))
        label_id = cell.get("connectionLabelId", "")
        if edge is not None:
            if label_id.endswith("-card-src"):
                edge["multiplicity_from"] = cell.get("value", "")
            elif label_id.endswith("-card-tgt"):
                edge["multiplicity_to"] = cell.get("value", "")

    return _build_simple_xml(nodes_by_id, edges_by_id)


def _parse_attribute_value(value: str) -> dict:
    """Parst '+ nom: String' -> {"name": "nom", "type": "String"}."""
    value = (value or "").strip()
    match = _ATTR_PATTERN.match(value)
    if match:
        return {"name": match.group(1).strip(), "type": match.group(2).strip()}
    return {"name": value.lstrip("+-#~ ").strip(), "type": ""}


def _build_simple_xml(nodes_by_id: dict, edges_by_id: dict) -> str:
    """Baut das <model><nodes>/<edges>-XML aus den erkannten Elementen."""
    model_elem = ET.Element("model", attrib={"type": "UML-Klassendiagramm"})

    nodes_elem = ET.SubElement(model_elem, "nodes")
    for node in nodes_by_id.values():
        node_elem = ET.SubElement(nodes_elem, "node", attrib={
            "id": node["id"], "label": node["label"], "type": "class",
        })
        for attr in node["attributes"]:
            ET.SubElement(node_elem, "attribute", attrib={
                "name": attr["name"], "type": attr["type"],
            })

    edges_elem = ET.SubElement(model_elem, "edges")
    for edge in edges_by_id.values():
        ET.SubElement(edges_elem, "edge", attrib={
            "from":              edge["from"],
            "to":                edge["to"],
            "type":              edge["type"],
            "label":             edge["label"],
            "multiplicity_from": edge["multiplicity_from"],
            "multiplicity_to":   edge["multiplicity_to"],
        })

    return ET.tostring(model_elem, encoding="unicode")
