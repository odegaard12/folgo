"""Lector mínimo de FIT: saca los mensajes que hacen falta, sin dependencias."""
import struct

# tipo base -> (formato, valor que significa «sin dato»)
TIPOS = {0: ("B", 0xFF), 1: ("b", 0x7F), 2: ("B", 0xFF), 3: ("h", 0x7FFF), 4: ("H", 0xFFFF), 5: ("i", 0x7FFFFFFF),
         6: ("I", 0xFFFFFFFF), 8: ("f", None), 9: ("d", None), 10: ("B", 0), 11: ("H", 0), 12: ("I", 0), 13: ("B", 0xFF),
         14: ("q", 2**63 - 1), 15: ("Q", 2**64 - 1), 16: ("Q", 0)}
EPOCA = 631065600    # los FIT cuentan segundos desde 1989-12-31


def leer(b, quiero):
    """Genera (mensaje, {campo: valor}) de los números de mensaje pedidos. Si el fichero está cortado, da lo que haya."""
    pos = 0
    while pos + 12 <= len(b) and b[pos + 8:pos + 12] == b".FIT":
        cab, largo = b[pos], struct.unpack_from("<I", b, pos + 4)[0]
        fin = min(len(b), pos + cab + largo)
        try:
            yield from _bloque(b, pos + cab, fin, quiero)
        except (struct.error, IndexError, KeyError):
            return
        pos = pos + cab + largo + 2


def _bloque(b, p, fin, quiero):
    defs, ultimo = {}, 0
    while p < fin:
        h = b[p]
        p += 1
        comprimida = h & 0x80
        local = (h >> 5) & 3 if comprimida else h & 15
        if not comprimida and h & 0x40:
            orden = ">" if b[p + 1] else "<"
            num, n = struct.unpack_from(orden + "H", b, p + 2)[0], b[p + 4]
            p += 5
            interesa, formato, saca = num in quiero, [orden], []
            for _ in range(n):       # un solo «unpack» por mensaje: leer campo a campo es diez veces más lento
                campo, tam, tipo = b[p], b[p + 1], b[p + 2] & 31
                p += 3
                f, nada = TIPOS.get(tipo, ("", None))
                cabe = struct.calcsize("=" + f) if f else 0
                if cabe and tam >= cabe and (interesa or campo == 253):
                    formato.append(f)
                    saca.append((campo, nada))
                    tam -= cabe
                if tam:
                    formato.append(f"{tam}x")
            if h & 0x20:             # campos de desarrollador: se saltan
                formato.append("".join(f"{b[p + 2 + i * 3]}x" for i in range(b[p])))
                p += 1 + b[p] * 3
            defs[local] = (num, interesa, struct.Struct("".join(formato)), saca)
            continue
        num, interesa, est, saca = defs[local]
        m = {c: v for (c, nada), v in zip(saca, est.unpack_from(b, p)) if v != nada and v == v}
        p += est.size
        if comprimida:
            ultimo += ((h & 31) - ultimo) & 31
            m[253] = ultimo
        elif 253 in m:
            ultimo = m[253]
        if interesa and p <= fin:
            yield num, m
