# =============================================================================
# analyzer/parser.py
# Schritt 1 der Analyse-Pipeline
# Empfängt einen XML-String und gibt eine einheitliche JSON-Struktur zurück
# Diese Struktur wird von allen anderen Modulen der Pipeline verwendet
# =============================================================================
#Anfang sprint 2
import xml.etree.ElementTree as ET  # Python-Standardbibliothek für XML
from analyzer.mxgraph_adapter import is_mxgraph_format, convert_to_simple_xml


def parse_xml(xml_string: str) -> dict:
    """
    Liest einen XML-String ein und wandelt ihn in JSON um.

    Akzeptiert sowohl das einfache <model>-Format als auch das
    Cell-basierte GraphDataModel-Format (Gruppe-3-Werkzeug) - letzteres
    wird zuerst über analyzer/mxgraph_adapter.py konvertiert
    (Adapter-Pattern, siehe Pflichtenheft Abschnitt 6).

    Parameter:
        xml_string (str) : das XML-Modell des Studierenden als Text

    Rückgabe (dict) :
        Erfolg  → { "model_type", "nodes", "edges", "metadata" }
        Fehler  → { "error": "Fehlerbeschreibung" }
    """

    if is_mxgraph_format(xml_string):
        xml_string = convert_to_simple_xml(xml_string)

    # ------------------------------------------------------------------
    # XML einlesen – bei ungültigem XML sofort Fehler zurückgeben
    # ------------------------------------------------------------------
    try:
        root = ET.fromstring(xml_string.strip())
    except ET.ParseError as e:
        return {"error": str(e)}

    # ------------------------------------------------------------------
    # Modelltyp auslesen
    # Beispiel : <model type="UML-Klassendiagramm"> → "UML-Klassendiagramm"
    # ------------------------------------------------------------------
    model_type = root.attrib.get("type", "unknown")

    nodes = []  # Liste aller Klassen / Entitäten
    edges = []  # Liste aller Beziehungen

    # ------------------------------------------------------------------
    # KNOTEN einlesen
    # Beispiel : <node id="1" label="Student" type="class">
    # ------------------------------------------------------------------
    nodes_elem = root.find("nodes")

    if nodes_elem is not None:
        for node in nodes_elem.findall("node"):

            node_data = {
                "id":         node.attrib.get("id",    ""),
                "label":      node.attrib.get("label", ""),
                "type":       node.attrib.get("type",  ""),
                "attributes": []
            }

            # Attribute des Knotens einlesen
            # Beispiel : <attribute name="matrikelnummer" type="int"/>
            for attr in node.findall("attribute"):
                node_data["attributes"].append({
                    "name": attr.attrib.get("name", ""),
                    "type": attr.attrib.get("type", ""),
                })

            nodes.append(node_data)

    # ------------------------------------------------------------------
    # KANTEN einlesen
    # Beispiel : <edge from="1" to="2" type="association" label="belegt"/>
    # ------------------------------------------------------------------
    edges_elem = root.find("edges")

    if edges_elem is not None:
        for edge in edges_elem.findall("edge"):
            edges.append({
                "from":              edge.attrib.get("from",              ""),
                "to":                edge.attrib.get("to",                ""),
                "type":              edge.attrib.get("type",              ""),
                "label":             edge.attrib.get("label",             ""),
                "multiplicity_from": edge.attrib.get("multiplicity_from", ""),
                "multiplicity_to":   edge.attrib.get("multiplicity_to",   ""),
            })

    # ------------------------------------------------------------------
    # Ergebnis zurückgeben
    # ------------------------------------------------------------------
    return {
        "model_type": model_type,
        "nodes":      nodes,
        "edges":      edges,
        "metadata": {
            "node_count": len(nodes),
            "edge_count": len(edges),
        }
    }
# Ende sprint 2