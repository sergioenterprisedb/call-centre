#!/usr/bin/env python3
"""Build app/static/countries.json (what the country picker, the map and the patient generator need) and
app/static/world.json (coarse outlines of every country, the backdrop of the multi-country map).

Outlines come from Natural Earth (public domain, 50m admin-0). Usage:
    pip install pyshp
    python3 tools/build_countries.py path/to/ne_50m_admin_0_countries   # no extension
Everything else (cities, hospitals, name pools) is edited here. Fictional data only.
"""
import json
import math
import sys
from pathlib import Path

import shapefile

# code -> Natural Earth ADMIN name (or a list of names: the European Union), flag, view box (lon0, lat0, lon1, lat1), phone prefix, national-id label,
# five sites (the first three form the PGD cluster, the last two are spares for "Add node"):
# (city, lon, lat, hospital), first names, last names
EU = ["Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany",
      "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta", "Netherlands", "Poland", "Portugal",
      "Romania", "Slovakia", "Slovenia", "Spain", "Sweden"]

C = {
    "es": dict(admin="Spain", name="Spain", flag="🇪🇸", view=(-10.5, 35.5, 4.8, 44.3), phone="+34 6", nid="DNI",
        sites=[("Madrid", -3.70, 40.42, "Hospital General de Madrid"), ("Barcelona", 2.17, 41.39, "Hospital General de Barcelona"),
               ("Sevilla", -5.98, 37.39, "Hospital General de Sevilla"), ("Valencia", -0.38, 39.47, "Hospital General de Valencia"),
               ("Bilbao", -2.93, 43.26, "Hospital General de Bilbao")],
        first=["Lucía", "Álvaro", "Carmen", "Pablo", "Marta", "Iker", "Sofía", "Jorge", "Elena", "Hugo", "Irene", "Raúl"],
        last=["Navarro", "Iglesias", "Ortega", "Castillo", "Ferrer", "Molina", "Vidal", "Campos", "Serrano", "Lozano", "Pastor", "Cano"]),
    "pt": dict(admin="Portugal", name="Portugal", flag="🇵🇹", view=(-10.6, 36.6, -5.4, 42.4), phone="+351 9", nid="NIF",
        sites=[("Lisbon", -9.14, 38.72, "Hospital Geral de Lisboa"), ("Porto", -8.61, 41.15, "Hospital Geral do Porto"),
               ("Coimbra", -8.42, 40.21, "Hospital Geral de Coimbra"), ("Faro", -7.93, 37.02, "Hospital Geral de Faro"),
               ("Braga", -8.42, 41.55, "Hospital Geral de Braga")],
        first=["Inês", "João", "Beatriz", "Tiago", "Mariana", "Rúben", "Matilde", "Diogo", "Leonor", "Nuno", "Carolina", "Rui"],
        last=["Carvalho", "Teixeira", "Monteiro", "Pinto", "Barbosa", "Nogueira", "Rocha", "Azevedo", "Faria", "Coelho", "Sampaio", "Matos"]),
    "fr": dict(admin="France", name="France", flag="🇫🇷", view=(-5.5, 41.0, 9.8, 51.5), phone="+33 6", nid="NIR",
        sites=[("Paris", 2.35, 48.86, "Hôpital Central de Paris"), ("Lyon", 4.84, 45.76, "Hôpital Central de Lyon"),
               ("Marseille", 5.37, 43.30, "Hôpital Central de Marseille"), ("Toulouse", 1.44, 43.60, "Hôpital Central de Toulouse"),
               ("Lille", 3.06, 50.63, "Hôpital Central de Lille")],
        first=["Camille", "Louis", "Manon", "Hugo", "Léa", "Théo", "Chloé", "Nathan", "Inès", "Lucas", "Jade", "Maxime"],
        last=["Lefèvre", "Moreau", "Fournier", "Girard", "Bonnet", "Dupuis", "Lambert", "Fontaine", "Rousseau", "Blanc", "Garnier", "Chevalier"]),
    "it": dict(admin="Italy", name="Italy", flag="🇮🇹", view=(6.0, 36.3, 19.0, 47.3), phone="+39 3", nid="Codice fiscale",
        sites=[("Rome", 12.50, 41.90, "Ospedale Generale di Roma"), ("Milan", 9.19, 45.46, "Ospedale Generale di Milano"),
               ("Naples", 14.27, 40.85, "Ospedale Generale di Napoli"), ("Turin", 7.69, 45.07, "Ospedale Generale di Torino"),
               ("Bari", 16.87, 41.12, "Ospedale Generale di Bari")],
        first=["Giulia", "Luca", "Sara", "Marco", "Chiara", "Matteo", "Francesca", "Andrea", "Elisa", "Davide", "Alice", "Stefano"],
        last=["Bianchi", "Romano", "Colombo", "Ricci", "Marino", "Greco", "Bruno", "Gallo", "Conti", "De Luca", "Mancini", "Costa"]),
    "de": dict(admin="Germany", name="Germany", flag="🇩🇪", view=(5.5, 47.0, 15.5, 55.3), phone="+49 15", nid="Versichertennr.",
        sites=[("Berlin", 13.40, 52.52, "Stadtklinikum Berlin"), ("Munich", 11.58, 48.14, "Stadtklinikum München"),
               ("Hamburg", 9.99, 53.55, "Stadtklinikum Hamburg"), ("Frankfurt", 8.68, 50.11, "Stadtklinikum Frankfurt"),
               ("Cologne", 6.96, 50.94, "Stadtklinikum Köln")],
        first=["Anna", "Lukas", "Laura", "Jonas", "Lena", "Felix", "Julia", "Maximilian", "Katharina", "Paul", "Sophie", "Tim"],
        last=["Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann", "Koch", "Richter", "Klein", "Wolf"]),
    "ch": dict(admin="Switzerland", name="Switzerland", flag="🇨🇭", view=(5.8, 45.7, 10.6, 47.9), phone="+41 7", nid="AHV-Nr.",
        sites=[("Zurich", 8.54, 47.38, "Universitätsspital Zürich"), ("Geneva", 6.14, 46.20, "Hôpital Général de Genève"),
               ("Bern", 7.45, 46.95, "Inselspital Bern"), ("Basel", 7.59, 47.56, "Universitätsspital Basel"),
               ("Lugano", 8.95, 46.01, "Ospedale Regionale di Lugano")],
        first=["Lea", "Noah", "Mia", "Luca", "Emma", "Elias", "Anna", "Nico", "Lara", "Jan", "Sarah", "Reto"],
        last=["Müller", "Meier", "Schmid", "Keller", "Weber", "Huber", "Schneider", "Steiner", "Fischer", "Gerber", "Brunner", "Baumann"]),
    "gb": dict(admin="United Kingdom", name="United Kingdom", flag="🇬🇧", view=(-8.6, 49.8, 2.2, 59.0), phone="+44 7", nid="NHS number",
        sites=[("London", -0.13, 51.51, "London General Hospital"), ("Manchester", -2.24, 53.48, "Manchester General Hospital"),
               ("Edinburgh", -3.19, 55.95, "Edinburgh General Hospital"), ("Birmingham", -1.90, 52.49, "Birmingham General Hospital"),
               ("Cardiff", -3.18, 51.48, "Cardiff General Hospital")],
        first=["Olivia", "Oliver", "Amelia", "George", "Isla", "Harry", "Ava", "Jack", "Emily", "Noah", "Grace", "Charlie"],
        last=["Taylor", "Davies", "Evans", "Thomas", "Roberts", "Walker", "Wright", "Robinson", "Thompson", "Hughes", "Edwards", "Green"]),
    "ma": dict(admin=["Morocco", "Western Sahara"], name="Morocco", flag="🇲🇦", view=(-17.5, 20.5, -0.5, 36.2), phone="+212 6", nid="CIN",
        sites=[("Casablanca", -7.59, 33.57, "Hôpital Général de Casablanca"), ("Rabat", -6.84, 34.02, "Hôpital Général de Rabat"),
               ("Marrakech", -8.00, 31.63, "Hôpital Général de Marrakech"), ("Tangier", -5.80, 35.76, "Hôpital Général de Tanger"),
               ("Dakhla", -15.96, 23.68, "Hôpital Général de Dakhla")],
        first=["Yasmine", "Youssef", "Salma", "Amine", "Imane", "Karim", "Nadia", "Omar", "Hajar", "Bilal", "Sara", "Rachid"],
        last=["El Idrissi", "Benali", "Haddad", "Mansouri", "Bennani", "Alaoui", "Tazi", "Chraibi", "Fassi", "Lahlou", "Berrada", "Saidi"]),
    "nl": dict(admin="Netherlands", name="Netherlands", flag="🇳🇱", view=(3.0, 50.6, 7.5, 53.7), phone="+31 6", nid="BSN",
        sites=[("Amsterdam", 4.90, 52.37, "Stadsziekenhuis Amsterdam"), ("Rotterdam", 4.48, 51.92, "Stadsziekenhuis Rotterdam"),
               ("Groningen", 6.57, 53.22, "Stadsziekenhuis Groningen"), ("Eindhoven", 5.47, 51.44, "Stadsziekenhuis Eindhoven"),
               ("Utrecht", 5.12, 52.09, "Stadsziekenhuis Utrecht")],
        first=["Emma", "Daan", "Julia", "Sem", "Sophie", "Finn", "Tess", "Bram", "Lotte", "Thijs", "Noor", "Ruben"],
        last=["de Vries", "Jansen", "van den Berg", "Bakker", "Visser", "Smit", "Meijer", "de Boer", "Mulder", "Bos", "Vos", "Peters"]),
    "eu": dict(admin=EU, name="European Union", flag="🇪🇺", view=(-11.0, 34.0, 35.0, 70.0), phone="+32 4", nid="Health insurance no.",
        sites=[("Brussels", 4.35, 50.85, "Centre Hospitalier de Bruxelles"), ("Madrid", -3.70, 40.42, "Hospital General de Madrid"),
               ("Warsaw", 21.01, 52.23, "Szpital Centralny w Warszawie"), ("Rome", 12.50, 41.90, "Ospedale Generale di Roma"),
               ("Stockholm", 18.07, 59.33, "Stockholms Centralsjukhus")],
        first=["Emma", "Lucas", "Sofía", "Mateo", "Zofia", "Jan", "Giulia", "Luca", "Astrid", "Elias", "Chloé", "Noah"],
        last=["Peeters", "García", "Kowalski", "Rossi", "Lindberg", "Dubois", "Nowak", "Ferrari", "Andersson", "Janssens", "Wiśniewski", "Moreno"]),
    "mx": dict(admin="Mexico", name="Mexico", flag="🇲🇽", view=(-118.5, 14.3, -86.5, 32.8), phone="+52 1", nid="CURP",
        sites=[("Mexico City", -99.13, 19.43, "Hospital General de la Ciudad de México"), ("Guadalajara", -103.35, 20.67, "Hospital General de Guadalajara"),
               ("Monterrey", -100.32, 25.67, "Hospital General de Monterrey"), ("Mérida", -89.62, 20.97, "Hospital General de Mérida"),
               ("Tijuana", -117.04, 32.51, "Hospital General de Tijuana")],
        first=["Valentina", "Santiago", "Ximena", "Mateo", "Regina", "Emiliano", "Camila", "Diego", "Renata", "Leonardo", "Fernanda", "Axel"],
        last=["Hernández", "López", "Martínez", "González", "Pérez", "Ramírez", "Flores", "Gómez", "Morales", "Jiménez", "Reyes", "Cruz"]),
    "br": dict(admin="Brazil", name="Brazil", flag="🇧🇷", view=(-74.0, -34.0, -34.0, 5.6), phone="+55 11 9", nid="CPF",
        sites=[("São Paulo", -46.63, -23.55, "Hospital Geral de São Paulo"), ("Rio de Janeiro", -43.17, -22.91, "Hospital Geral do Rio de Janeiro"),
               ("Brasília", -47.93, -15.78, "Hospital Geral de Brasília"), ("Salvador", -38.50, -12.97, "Hospital Geral de Salvador"),
               ("Manaus", -60.02, -3.12, "Hospital Geral de Manaus")],
        first=["Maria", "Gabriel", "Alice", "Miguel", "Helena", "Arthur", "Laura", "Heitor", "Manuela", "Davi", "Valentina", "Bernardo"],
        last=["Silva", "Santos", "Oliveira", "Souza", "Pereira", "Costa", "Rodrigues", "Almeida", "Nascimento", "Lima", "Araújo", "Ribeiro"]),
    "il": dict(admin="Israel", name="Israel", flag="🇮🇱", view=(34.1, 29.3, 36.0, 33.4), phone="+972 5", nid="Teudat Zehut",
        sites=[("Jerusalem", 35.21, 31.77, "Jerusalem Medical Center"), ("Tel Aviv", 34.78, 32.08, "Tel Aviv Medical Center"),
               ("Haifa", 34.99, 32.79, "Haifa Medical Center"), ("Beersheba", 34.79, 31.25, "Beersheba Medical Center"),
               ("Eilat", 34.95, 29.56, "Eilat Medical Center")],
        first=["Noa", "Daniel", "Yael", "David", "Maya", "Itai", "Tamar", "Omer", "Shira", "Eitan", "Lior", "Amit"],
        last=["Cohen", "Levi", "Mizrahi", "Peretz", "Biton", "Dahan", "Avraham", "Friedman", "Katz", "Azoulay", "Shapiro", "Golan"]),
    "ae": dict(admin="United Arab Emirates", name="United Arab Emirates", flag="🇦🇪", view=(51.0, 22.3, 56.6, 26.4), phone="+971 5", nid="Emirates ID",
        sites=[("Abu Dhabi", 54.37, 24.45, "Abu Dhabi General Hospital"), ("Dubai", 55.27, 25.20, "Dubai General Hospital"),
               ("Ras Al Khaimah", 55.94, 25.79, "Ras Al Khaimah General Hospital"), ("Al Ain", 55.76, 24.21, "Al Ain General Hospital"),
               ("Fujairah", 56.33, 25.12, "Fujairah General Hospital")],
        first=["Mohammed", "Fatima", "Ahmed", "Mariam", "Khalid", "Aisha", "Omar", "Noura", "Saeed", "Latifa", "Hamad", "Shamsa"],
        last=["Al Mazrouei", "Al Suwaidi", "Al Nuaimi", "Al Hashimi", "Al Shamsi", "Al Kaabi", "Al Dhaheri", "Al Falasi", "Al Mansoori", "Al Ketbi", "Al Marri", "Al Zaabi"]),
    "sa": dict(admin="Saudi Arabia", name="Saudi Arabia", flag="🇸🇦", view=(34.3, 15.8, 56.0, 32.4), phone="+966 5", nid="National ID",
        sites=[("Riyadh", 46.68, 24.71, "Riyadh General Hospital"), ("Jeddah", 39.17, 21.54, "Jeddah General Hospital"),
               ("Dammam", 50.10, 26.43, "Dammam General Hospital"), ("Medina", 39.61, 24.47, "Medina General Hospital"),
               ("Abha", 42.51, 18.22, "Abha General Hospital")],
        first=["Abdullah", "Nourah", "Faisal", "Sarah", "Fahad", "Reem", "Turki", "Lama", "Sultan", "Hessa", "Nawaf", "Abeer"],
        last=["Al Otaibi", "Al Qahtani", "Al Ghamdi", "Al Harbi", "Al Zahrani", "Al Shehri", "Al Dossari", "Al Mutairi", "Al Anazi", "Al Shammari", "Al Subaie", "Al Rashid"]),
    "eg": dict(admin="Egypt", name="Egypt", flag="🇪🇬", view=(24.5, 21.7, 37.0, 31.9), phone="+20 1", nid="National ID",
        sites=[("Cairo", 31.24, 30.04, "Cairo General Hospital"), ("Alexandria", 29.92, 31.20, "Alexandria General Hospital"),
               ("Luxor", 32.64, 25.69, "Luxor General Hospital"), ("Aswan", 32.90, 24.09, "Aswan General Hospital"),
               ("Hurghada", 33.81, 27.26, "Hurghada General Hospital")],
        first=["Mohamed", "Nour", "Ahmed", "Salma", "Mahmoud", "Mariam", "Youssef", "Hana", "Omar", "Farida", "Karim", "Laila"],
        last=["Hassan", "Ibrahim", "Mostafa", "Abdelrahman", "Farouk", "Soliman", "Fahmy", "Nasser", "Hegazy", "Shehata", "Mansour", "Gamal"]),
    "in": dict(admin="India", name="India", flag="🇮🇳", view=(67.5, 6.0, 98.0, 36.0), phone="+91 9", nid="Aadhaar",
        sites=[("Delhi", 77.21, 28.61, "Delhi General Hospital"), ("Mumbai", 72.88, 19.08, "Mumbai General Hospital"),
               ("Chennai", 80.27, 13.08, "Chennai General Hospital"), ("Kolkata", 88.36, 22.57, "Kolkata General Hospital"),
               ("Bengaluru", 77.59, 12.97, "Bengaluru General Hospital")],
        first=["Aarav", "Ananya", "Vivaan", "Diya", "Arjun", "Isha", "Rohan", "Priya", "Kabir", "Meera", "Aditya", "Kavya"],
        last=["Sharma", "Patel", "Iyer", "Reddy", "Nair", "Gupta", "Singh", "Kapoor", "Mehta", "Banerjee", "Desai", "Joshi"]),
    "my": dict(admin="Malaysia", name="Malaysia", flag="🇲🇾", view=(99.4, 0.7, 119.5, 7.5), phone="+60 1", nid="MyKad",
        sites=[("Kuala Lumpur", 101.69, 3.14, "Kuala Lumpur General Hospital"), ("George Town", 100.33, 5.41, "Penang General Hospital"),
               ("Kota Kinabalu", 116.07, 5.98, "Kota Kinabalu General Hospital"), ("Johor Bahru", 103.74, 1.49, "Johor Bahru General Hospital"),
               ("Kuching", 110.35, 1.55, "Kuching General Hospital")],
        first=["Muhammad", "Nur", "Ahmad", "Siti", "Wei", "Mei", "Raj", "Priya", "Aiman", "Aisyah", "Jun", "Li"],
        last=["Tan", "Lim", "Lee", "Wong", "Abdullah", "Ismail", "Ibrahim", "Krishnan", "Rahman", "Hassan", "Chong", "Nair"]),
    "au": dict(admin="Australia", name="Australia", flag="🇦🇺", view=(112.5, -44.5, 154.5, -10.0), phone="+61 4", nid="Medicare number",
        sites=[("Sydney", 151.21, -33.87, "Sydney General Hospital"), ("Melbourne", 144.96, -37.81, "Melbourne General Hospital"),
               ("Perth", 115.86, -31.95, "Perth General Hospital"), ("Brisbane", 153.03, -27.47, "Brisbane General Hospital"),
               ("Adelaide", 138.60, -34.93, "Adelaide General Hospital")],
        first=["Charlotte", "Oliver", "Mia", "Jack", "Chloe", "William", "Ruby", "Thomas", "Matilda", "Lachlan", "Isla", "Cooper"],
        last=["Smith", "Jones", "Williams", "Brown", "Wilson", "Taylor", "Anderson", "Campbell", "Mitchell", "Kelly", "Ryan", "Murray"]),
}



def dp(pts, eps):
    """Douglas-Peucker on a list of (lon, lat)."""
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy) or 1e-12
    idx, dmax = 0, 0.0
    for i in range(1, len(pts) - 1):
        d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / norm
        if d > dmax:
            idx, dmax = i, d
    if dmax <= eps:
        return [pts[0], pts[-1]]
    return dp(pts[: idx + 1], eps)[:-1] + dp(pts[idx:], eps)


def simplify_ring(pts, eps):
    """A closed ring collapses under plain Douglas-Peucker, so split it at the point farthest from the start."""
    far = max(range(len(pts)), key=lambda i: (pts[i][0] - pts[0][0]) ** 2 + (pts[i][1] - pts[0][1]) ** 2)
    return dp(pts[: far + 1], eps)[:-1] + dp(pts[far:], eps)


def rings_of(shape):
    parts = list(shape.parts) + [len(shape.points)]
    return [shape.points[parts[i]:parts[i + 1]] for i in range(len(parts) - 1)]


def bbox(r):
    xs, ys = [p[0] for p in r], [p[1] for p in r]
    return min(xs), min(ys), max(xs), max(ys)


def hit(a, b):
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def main(path):
    sf = shapefile.Reader(path)
    names = [f[0] for f in sf.fields[1:]]
    by_admin = {}
    for sr in sf.shapeRecords():
        by_admin[dict(zip(names, sr.record))["ADMIN"]] = sr.shape
    out = {}
    for code, c in C.items():
        v = c["view"]
        pad = 2.5
        window = (v[0] - pad, v[1] - pad, v[2] + pad, v[3] + pad)
        own, near = [], []
        for admin, shape in by_admin.items():
            is_own = admin in (c["admin"] if isinstance(c["admin"], list) else [c["admin"]])
            for r in rings_of(shape):
                bb = bbox(r)
                if not hit(bb, window if not is_own else v) or len(r) < 4:
                    continue
                if not is_own and (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.15:
                    continue  # skip islands of neighbours
                s = simplify_ring([tuple(p) for p in r], 0.02 if is_own else 0.06)
                if len(s) < 4:
                    continue
                (own if is_own else near).append([[round(x, 2), round(y, 2)] for x, y in s])
        out[code] = {
            "code": code, "name": c["name"], "flag": c["flag"], "view": v, "phone": c["phone"], "nid": c["nid"],
            "sites": [{"city": s[0], "lon": s[1], "lat": s[2], "hospital": s[3]} for s in c["sites"]],
            "first": c["first"], "last": c["last"], "outline": own, "neighbours": near,
        }
        print(code, len(own), "own rings,", len(near), "neighbour rings,", sum(map(len, own + near)), "points")
    static = Path(__file__).resolve().parent.parent / "app" / "static"
    dest = static / "countries.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print("wrote", dest, dest.stat().st_size // 1024, "KB")

    # World backdrop for the multi-country map: every country of the picker as its own entry (so it can be highlighted),
    # the rest of the world as a single "other" entry. Heavily simplified: it is only seen at continent scale.
    world = {"other": []}
    own_of = {a: code for code, c in C.items() if code != "eu" for a in (c["admin"] if isinstance(c["admin"], list) else [c["admin"]])}
    for admin, shape in by_admin.items():
        key = own_of.get(admin)
        for r in rings_of(shape):
            if len(r) < 4:
                continue
            bb = bbox(r)
            if key is None and (bb[2] - bb[0]) * (bb[3] - bb[1]) < 1.5:
                continue
            if key and (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.02:
                continue
            s = simplify_ring([tuple(p) for p in r], 0.12)
            if len(s) < 4:
                continue
            world.setdefault(key or "other", []).append([[round(x, 1), round(y, 1)] for x, y in s])
    dest = static / "world.json"
    dest.write_text(json.dumps(world, separators=(",", ":")))
    print("wrote", dest, dest.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
