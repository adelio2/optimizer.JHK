from optimizer_jhk.diagnostics import GIB, MemorySnapshot


def demo_snapshot():
    return MemorySnapshot(8 * GIB, GIB, 9 * GIB, 16 * GIB,
                          "SIMULACIÓN · datos ficticios", "Escenario fijo de laboratorio")
