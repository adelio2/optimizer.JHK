"""An in-memory laboratory. No registry, files, services or process writes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Plan:
    target: str
    before: bool
    after: bool
    revision: int


@dataclass(frozen=True)
class Outcome:
    status: str
    detail: str


class Lab:
    TARGET = "JHK.Lab.ChatDemo"

    def __init__(self):
        self.enabled = True
        self.revision = 0
        self.history = []
        self.recovery_required = False

    def plan(self):
        return Plan(self.TARGET, self.enabled, False, self.revision)

    def apply(self, plan, *, approved=False, fault="none"):
        if self.recovery_required:
            return self._result("blocked", "Laboratorio detenido tras un fallo de reversión. Reinicia el laboratorio ficticio para continuar.")
        if not approved:
            return self._result("blocked", "Falta la aprobación de la simulación.")
        if plan.target != self.TARGET or plan.after is not False:
            return self._result("blocked", "El laboratorio solo permite su acción ficticia predefinida.")
        if fault not in {"none", "denied", "verify", "rollback"}:
            return self._result("blocked", "Escenario de error desconocido.")
        if plan.revision != self.revision or plan.before != self.enabled:
            return self._result("conflict", "El estado cambió desde la vista previa. Genera un nuevo plan.")
        if fault == "denied":
            return self._result("blocked", "Acceso denegado simulado: ninguna modificación.")
        if self.enabled == plan.after:
            return self._result("unchanged", "El ajuste ficticio ya tiene el valor solicitado.")
        self.enabled = plan.after
        self.revision += 1
        if fault in {"verify", "rollback"}:
            if fault == "rollback":
                self.recovery_required = True
                return self._result("recovery_required", "Fallaron la verificación y la reversión simuladas. Estado ficticio desactivado; requiere recuperación manual en el laboratorio.")
            self.enabled = plan.before
            self.revision += 1
            return self._result("rolled_back", "Falló la verificación simulada; se restauró el valor ficticio original.")
        return self._result("applied", "Inicio ficticio desactivado y verificado. Windows no fue modificado.")

    def _result(self, status, detail):
        result = Outcome(status, detail)
        self.history.append(result)
        return result
