import json
import time

from .errors import ConflictError, ForbiddenError, NotFoundError


TRANSITIONS = {
    "pending": {"cancelled"},
    "assigned": {"accepted", "cancelled"},
    "accepted": {"en_route", "cancelled"},
    "en_route": {"arrived", "cancelled"},
    "arrived": {"transporting", "cancelled"},
    "transporting": {"completed", "cancelled"},
}


class AmbulanceService:
    def __init__(self, graph, ambulances, hospitals, store):
        self.graph = graph
        self.ambulances = ambulances
        self.hospitals = hospitals
        self.store = store
        self.restore_active_cases()

    def restore_active_cases(self):
        with self.store.connection() as con:
            active = con.execute(
                """SELECT id,ambulance_id,hospital_id FROM cases
                WHERE stage IN ('assigned','accepted','en_route','arrived','transporting')"""
            ).fetchall()
        for row in active:
            ambulance = next((item for item in self.ambulances if item["id"] == row["ambulance_id"]), None)
            if ambulance:
                ambulance.update(status="busy", case=row["id"])
            if row["hospital_id"] is not None and 0 <= row["hospital_id"] < len(self.hospitals):
                hospital = self.hospitals[row["hospital_id"]]
                hospital["beds"] = max(0, hospital["beds"] - 1)

    def snapshot(self, center, mode, notice):
        return {
            "mode": mode,
            "notice": notice,
            "center": center,
            "ambs": [
                {
                    "id": item["id"],
                    "lat": item["pos"][0],
                    "lon": item["pos"][1],
                    "status": item["status"],
                    "case": item["case"],
                    "home": self.hospitals[item["home"]]["name"],
                }
                for item in self.ambulances
            ],
            "hosps": [
                {
                    "id": hospital["id"],
                    "name": hospital["name"],
                    "specialties": hospital["sp"],
                    "available_slots": hospital["beds"],
                    "lat": self.graph.nodes[hospital["node"]][0],
                    "lon": self.graph.nodes[hospital["node"]][1],
                }
                for hospital in self.hospitals
            ],
            "cases": self.store.rows(),
        }

    def _case_row(self, con, cid):
        row = con.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone()
        if not row:
            raise NotFoundError("Khong tim thay yeu cau")
        return row

    def dispatch(self, cid, ambulance_id=None, hospital_id=None):
        with self.store.connection(immediate=True) as con:
            row = self._case_row(con, cid)
            if row["stage"] != "pending":
                raise ConflictError("Yeu cau khong con o trang thai cho")

            patient_node = self.graph.nearest(row["lat"], row["lon"])

            if ambulance_id:
                ambulance = next((item for item in self.ambulances if item["id"] == ambulance_id), None)
                if not ambulance:
                    raise NotFoundError("Khong tim thay xe")
                if ambulance["status"] != "free":
                    raise ConflictError("Xe khong san sang")
            else:
                free = [item for item in self.ambulances if item["status"] == "free"]
                if not free:
                    raise ConflictError("Khong con xe mo phong san sang")
                choices = []
                for item in free:
                    distances, _ = self.graph.dijkstra(item["node"], [patient_node])
                    choices.append((distances.get(patient_node, 1e18), item))
                _, ambulance = min(choices, key=lambda choice: choice[0])

            if hospital_id is not None:
                if not 0 <= hospital_id < len(self.hospitals):
                    raise NotFoundError("Khong tim thay co so")
                hospital = self.hospitals[hospital_id]
                if hospital["beds"] <= 0:
                    raise ConflictError("Co so da het slot mo phong")
            else:
                eligible = [
                    item for item in self.hospitals
                    if item["beds"] > 0 and row["type"] in item["sp"]
                ]
                candidates = eligible or [item for item in self.hospitals if item["beds"] > 0]
                if not candidates:
                    raise ConflictError("Khong con co so voi slot mo phong")

                choices = []
                for item in candidates:
                    distances, _ = self.graph.dijkstra(patient_node, [item["node"]])
                    choices.append((distances.get(item["node"], 1e18), item))
                _, hospital = min(choices, key=lambda choice: choice[0])

            distances, previous = self.graph.dijkstra(ambulance["node"], [patient_node])
            eta = round(distances.get(patient_node, 1e9) / 60, 1)
            route_patient_nodes = self.graph.path(previous, ambulance["node"], patient_node)
            _, previous_hospital = self.graph.dijkstra(patient_node, [hospital["node"]])
            route_hospital_nodes = self.graph.path(previous_hospital, patient_node, hospital["node"])
            route_patient = [
                [self.graph.nodes[node][0], self.graph.nodes[node][1]]
                for node in route_patient_nodes
            ]
            route_hospital = [
                [self.graph.nodes[node][0], self.graph.nodes[node][1]]
                for node in route_hospital_nodes
            ]

            con.execute(
                """UPDATE cases SET updated_at=?,stage='assigned',ambulance_id=?,
                hospital_id=?,eta=?,route_to_patient=?,route_to_hospital=? WHERE id=?""",
                (
                    time.time(),
                    ambulance["id"],
                    hospital["id"],
                    eta,
                    json.dumps(route_patient),
                    json.dumps(route_hospital),
                    cid,
                ),
            )
            self.store.log(
                con,
                cid,
                "assigned",
                f"Phan cong xe {ambulance['id']} va co so {hospital['name']}.",
            )

            ambulance.update(status="busy", case=cid)
            hospital["beds"] -= 1

        return self.store.get(cid)

    def update_status(self, cid, stage, ambulance_id=None):
        with self.store.connection(immediate=True) as con:
            row = self._case_row(con, cid)
            if stage not in TRANSITIONS.get(row["stage"], set()):
                raise ConflictError(f"Khong the chuyen tu {row['stage']} sang {stage}")
            if ambulance_id and row["ambulance_id"] and ambulance_id != row["ambulance_id"]:
                raise ForbiddenError("Xe nay khong duoc gan cho yeu cau hien tai.")

            con.execute(
                "UPDATE cases SET stage=?,updated_at=? WHERE id=?",
                (stage, time.time(), cid),
            )
            self.store.log(con, cid, stage, "Cap nhat trang thai.")

            ambulance = next(
                (item for item in self.ambulances if item["id"] == row["ambulance_id"]),
                None,
            ) if row["ambulance_id"] else None

            if ambulance and stage in ("en_route", "arrived"):
                patient_node = self.graph.nearest(row["lat"], row["lon"])
                ambulance["pos"] = self.graph.nodes[patient_node]
                ambulance["node"] = patient_node
            if ambulance and stage == "transporting" and row["hospital_id"] is not None:
                hospital = self.hospitals[row["hospital_id"]]
                ambulance["pos"] = self.graph.nodes[hospital["node"]]
                ambulance["node"] = hospital["node"]
            if stage in ("completed", "cancelled") and ambulance:
                ambulance.update(status="free", case=None)
                if row["hospital_id"] is not None:
                    hospital = self.hospitals[row["hospital_id"]]
                    hospital["beds"] += 1

        return self.store.get(cid)
