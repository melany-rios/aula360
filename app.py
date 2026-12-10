import calendar
from datetime import date, datetime, time
from io import BytesIO

import pandas as pd
import streamlit as st
import os

from data.datos_prueba import alumnos as alumnos_iniciales
from data.datos_prueba import asistencias as asistencias_iniciales
from data.datos_prueba import asignaciones as asignaciones_iniciales
from data.datos_prueba import cursos as cursos_iniciales
from data.datos_prueba import materias as materias_iniciales

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image


st.set_page_config(page_title="Aula360", page_icon="📚", layout="wide")

MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
]

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]

TIPOS_EVENTO = [
    "Feriado",
    "Conmemoración",
    "Receso",
    "Sin actividad escolar",
    "Artículo docente",
    "Examen",
    "Mesa de examen",
    "Acto / actividad institucional",
    "Reunión",
    "Otro",
]

TIPOS_EVALUACION = [
    "Evaluación escrita",
    "Evaluación oral",
    "Trabajo práctico individual",
    "Trabajo práctico grupal",
    "Revisión de carpeta",
]

CONCEPTUALES = [
    "Sin registrar",
    "Excelente",
    "Muy Bueno",
    "Bueno",
    "Regular",
    "En proceso",
]


# ============================================================
# INICIALIZACIÓN
# ============================================================

def inicializar():
    datos = {
        "cursos": cursos_iniciales,
        "materias": materias_iniciales,
        "asignaciones": asignaciones_iniciales,
        "alumnos": alumnos_iniciales,
        "asistencias": asistencias_iniciales,
    }

    for clave, valor in datos.items():
        if clave not in st.session_state:
            st.session_state[clave] = [dict(x) for x in valor]

    defaults = {
        "evaluaciones": [],
        "calificaciones_cuatrimestre": [],
        "observaciones": [],
        "eventos_calendario": [],
        "horarios": [],
        "fecha_calendario_seleccionada": date.today().isoformat(),
        "mes_calendario": date.today().month,
        "anio_calendario": date.today().year,
        "proximo_id_evento": 1,
        "proximo_id_horario": 1,
        "proximo_id_observacion": 1,
        "evento_form_version": 0,
        "horario_form_version": 0,
    }

    for clave, valor in defaults.items():
        if clave not in st.session_state:
            st.session_state[clave] = valor


def siguiente_id(lista):
    return max([x["id"] for x in lista], default=0) + 1


# ============================================================
# FUNCIONES DE CONSULTA
# ============================================================

def curso_nombre(cid):
    for x in st.session_state.cursos:
        if x["id"] == cid:
            return x["nombre"]
    return "Curso desconocido"


def materia_nombre(mid):
    for x in st.session_state.materias:
        if x["id"] == mid:
            return x["nombre"]
    return "Materia desconocida"


def asignacion(aid):
    for x in st.session_state.asignaciones:
        if x["id"] == aid:
            return x
    return None


def asignacion_nombre(aid):
    x = asignacion(aid)
    if x is None:
        return "Asignación desconocida"
    return curso_nombre(x["curso_id"]) + " - " + materia_nombre(x["materia_id"])


def alumno_nombre(aid):
    for x in st.session_state.alumnos:
        if x["id"] == aid:
            return x["apellido"] + ", " + x["nombre"]
    return "Alumno desconocido"


def evento_nombre(eid):
    for x in st.session_state.eventos_calendario:
        if x["id"] == eid:
            return x["tipo"] + " - " + x["descripcion"]
    return "Evento"


def horario_nombre(hid):
    for x in st.session_state.horarios:
        if x["id"] == hid:
            return (
                asignacion_nombre(x["asignacion_id"])
                + " - "
                + x["dia"]
                + " "
                + x["hora_inicio"]
            )
    return "Horario"


def fecha_texto(valor):
    return datetime.strptime(valor, "%Y-%m-%d").strftime("%d/%m/%Y")


def eventos_fecha(fecha):
    return [
        x for x in st.session_state.eventos_calendario
        if x["fecha"] == fecha
    ]


def alumnos_asignacion(aid):
    return [
        x for x in st.session_state.alumnos
        if x["asignacion_id"] == aid
    ]


# ============================================================
# ASISTENCIA
# ============================================================

def asistencia_existente(alumno_id, asignacion_id, fecha):
    for x in st.session_state.asistencias:
        if (
            x["alumno_id"] == alumno_id
            and x["asignacion_id"] == asignacion_id
            and x["fecha"] == fecha
        ):
            return x
    return None


def porcentaje_asistencia(alumno_id, asignacion_id):
    registros = [
        x for x in st.session_state.asistencias
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    if not registros:
        return 0

    buenos = sum(
        1 for x in registros
        if x["estado"] in ["presente", "justificado"]
    )

    return round(buenos * 100 / len(registros), 1)


# ============================================================
# CALIFICACIONES
# ============================================================

def calificacion_cuatri(alumno_id, asignacion_id, cuatri):
    for x in st.session_state.calificaciones_cuatrimestre:
        if (
            x["alumno_id"] == alumno_id
            and x["asignacion_id"] == asignacion_id
            and x["cuatrimestre"] == cuatri
        ):
            return x
    return None


def nota_final(alumno_id, asignacion_id):
    notas = []

    for cuatri in [1, 2]:
        x = calificacion_cuatri(
            alumno_id,
            asignacion_id,
            cuatri
        )

        if (
            x is not None
            and x.get("nota_numerica") is not None
        ):
            notas.append(x["nota_numerica"])

    if len(notas) != 2:
        return None

    return round(sum(notas) / 2, 2)


def evaluacion_por_id(evaluacion_id):
    for x in st.session_state.evaluaciones:
        if x["id"] == evaluacion_id:
            return x
    return None


def resultado_evaluacion_texto(evaluacion):
    """
    Devuelve el texto que debe mostrarse para una evaluación.
    La revisión de carpeta nunca se interpreta como nota numérica.
    """

    if evaluacion["tipo"] == "Revisión de carpeta":
        resultado = evaluacion.get("resultado")

        if resultado == "Completa":
            return "📁 Completa"

        if resultado == "Incompleta":
            return "📁 Incompleta"

        return "Sin registrar"

    resultado = evaluacion.get("resultado")

    if resultado is None:
        return "Pendiente"

    return str(resultado)


# ============================================================
# ALERTAS
# ============================================================

def obtener_alertas_alumno(alumno_id, asignacion_id):
    alertas = []

    # -----------------------------
    # Asistencia
    # -----------------------------

    porcentaje = porcentaje_asistencia(
        alumno_id,
        asignacion_id
    )

    registros = [
        x for x in st.session_state.asistencias
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    if registros and porcentaje < 80:
        alertas.append({
            "tipo": "Asistencia",
            "nivel": "Alta",
            "mensaje": f"Porcentaje de asistencia: {porcentaje}%."
        })

    elif registros and porcentaje < 85:
        alertas.append({
            "tipo": "Asistencia",
            "nivel": "Seguimiento",
            "mensaje": f"Porcentaje de asistencia: {porcentaje}%."
        })

    # -----------------------------
    # Rendimiento
    # -----------------------------

    notas = []

    for cuatri in [1, 2]:
        registro = calificacion_cuatri(
            alumno_id,
            asignacion_id,
            cuatri
        )

        if registro:
            nota = registro.get("nota_numerica")

            if nota is not None:
                notas.append(nota)

    if notas:
        promedio = round(
            sum(notas) / len(notas),
            2
        )

        if promedio < 6:
            alertas.append({
                "tipo": "Rendimiento",
                "nivel": "Alta",
                "mensaje": f"Promedio actual: {promedio}."
            })

        elif promedio < 7:
            alertas.append({
                "tipo": "Rendimiento",
                "nivel": "Seguimiento",
                "mensaje": f"Promedio actual: {promedio}."
            })

    # -----------------------------
    # Evaluaciones pendientes
    # -----------------------------

    evaluaciones = [
        x for x in st.session_state.evaluaciones
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    evaluaciones_numericas = [
        x for x in evaluaciones
        if x["tipo"] != "Revisión de carpeta"
    ]

    pendientes = [
        x for x in evaluaciones_numericas
        if x.get("resultado") is None
    ]

    if pendientes:
        alertas.append({
            "tipo": "Evaluaciones",
            "nivel": "Seguimiento",
            "mensaje": (
                f"Tiene {len(pendientes)} "
                f"evaluación/es pendiente/s."
            )
        })

    # -----------------------------
    # Carpeta incompleta
    # -----------------------------

    carpetas = [
        x for x in evaluaciones
        if x["tipo"] == "Revisión de carpeta"
    ]

    incompletas = [
        x for x in carpetas
        if x.get("resultado") == "Incompleta"
    ]

    if incompletas:
        alertas.append({
            "tipo": "Carpeta",
            "nivel": "Seguimiento",
            "mensaje": "Registra carpeta incompleta."
        })

    return alertas


def obtener_estado_alumno(alumno_id, asignacion_id):
    alertas = obtener_alertas_alumno(
        alumno_id,
        asignacion_id
    )

    if any(x["nivel"] == "Alta" for x in alertas):
        return "Requiere atención"

    if alertas:
        return "En seguimiento"

    return "Sin alertas"


# ============================================================
# CALENDARIO / HORARIOS
# ============================================================

def horario_colisiona(dia, inicio, fin, excluir_id=None):
    ni = datetime.combine(date.today(), inicio)
    nf = datetime.combine(date.today(), fin)

    for x in st.session_state.horarios:

        if excluir_id is not None and x["id"] == excluir_id:
            continue

        if x["dia"] != dia:
            continue

        ei = datetime.strptime(
            x["hora_inicio"],
            "%H:%M"
        ).time()

        ef = datetime.strptime(
            x["hora_fin"],
            "%H:%M"
        ).time()

        if (
            ni < datetime.combine(date.today(), ef)
            and nf > datetime.combine(date.today(), ei)
        ):
            return True

    return False


def afecta_asignacion(evento, aid):
    if not evento["afecta_clases"]:
        return False

    return (
        evento["alcance"] == "Todas mis clases"
        or evento["asignacion_id"] == aid
    )


def hay_suspension(fecha, aid):
    tipos = [
        "Feriado",
        "Receso",
        "Sin actividad escolar",
        "Artículo docente"
    ]

    return any(
        x["tipo"] in tipos
        and afecta_asignacion(x, aid)
        for x in eventos_fecha(fecha)
    )


# ============================================================
# ENCABEZADO DEL PDF
# ============================================================

def encabezado_pdf(canvas, documento):
    canvas.saveState()

    ancho, alto = A4

    ruta_logo = "assets/logo_escuela.png"

    # --------------------------------------------------------
    # LOGO
    # --------------------------------------------------------

    if os.path.exists(ruta_logo):

        canvas.drawImage(
            ruta_logo,
            1.5 * cm,
            alto - 2.7 * cm,
            width=2.2 * cm,
            height=2.2 * cm,
            preserveAspectRatio=True,
            mask="auto",
        )

    # --------------------------------------------------------
    # NOMBRE DE LA ESCUELA
    # --------------------------------------------------------

    canvas.setFont("Helvetica-Bold", 13)

    canvas.drawString(
        4.2 * cm,
        alto - 1.2 * cm,
        "ESCUELA TÉCNICA N° 2"
    )

    # --------------------------------------------------------
    # TÍTULO DEL INFORME
    # --------------------------------------------------------

    canvas.setFont("Helvetica", 10)

    canvas.drawString(
        4.2 * cm,
        alto - 1.8 * cm,
        "Informe individual de seguimiento"
    )

    canvas.setFont("Helvetica", 8)

    canvas.drawString(
        4.2 * cm,
        alto - 2.25 * cm,
        "Sistema de gestión y seguimiento docente - Aula360"
    )

    # --------------------------------------------------------
    # LÍNEA SEPARADORA
    # --------------------------------------------------------

    canvas.setLineWidth(0.8)

    canvas.line(
        1.5 * cm,
        alto - 3.0 * cm,
        ancho - 1.5 * cm,
        alto - 3.0 * cm
    )

    # --------------------------------------------------------
    # NÚMERO DE PÁGINA
    # --------------------------------------------------------

    canvas.setFont("Helvetica", 8)

    canvas.drawRightString(
        ancho - 1.5 * cm,
        1.0 * cm,
        f"Página {canvas.getPageNumber()}"
    )

    canvas.restoreState()

# ============================================================
# PDF INDIVIDUAL
# ============================================================

def generar_pdf_alumno(alumno_id, asignacion_id):

    alumno = next(
        x for x in st.session_state.alumnos
        if x["id"] == alumno_id
    )

    nombre_alumno = alumno_nombre(alumno_id)
    nombre_asignacion = asignacion_nombre(asignacion_id)

    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=3.5 * cm,
        bottomMargin=1.5 * cm,
    )

    estilos = getSampleStyleSheet()

    titulo = ParagraphStyle(
        "TituloAula360",
        parent=estilos["Title"],
        alignment=TA_CENTER,
        spaceAfter=15,
    )

    subtitulo = ParagraphStyle(
        "SubtituloAula360",
        parent=estilos["Heading2"],
        spaceBefore=10,
        spaceAfter=8,
    )

    elementos = []
   
    datos_alumno = [
        ["Alumno", nombre_alumno],
        ["Curso y materia", nombre_asignacion],
        [
            "Fecha del informe",
            date.today().strftime("%d/%m/%Y")
        ],
    ]

    tabla = Table(
        datos_alumno,
        colWidths=[5 * cm, 11 * cm]
    )

    tabla.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )

    elementos.append(tabla)
    elementos.append(Spacer(1, 15))

    # -----------------------------
    # ASISTENCIA
    # -----------------------------

    elementos.append(
        Paragraph(
            "1. Asistencia",
            subtitulo
        )
    )

    registros = [
        x for x in st.session_state.asistencias
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    presentes = sum(
        1 for x in registros
        if x["estado"] == "presente"
    )

    ausentes = sum(
        1 for x in registros
        if x["estado"] == "ausente"
    )

    justificados = sum(
        1 for x in registros
        if x["estado"] == "justificado"
    )

    porcentaje = porcentaje_asistencia(
        alumno_id,
        asignacion_id
    )

    datos_asistencia = [
        ["Registros", str(len(registros))],
        ["Presentes", str(presentes)],
        ["Ausentes", str(ausentes)],
        ["Justificados", str(justificados)],
        [
            "Porcentaje de asistencia",
            f"{porcentaje}%"
        ],
    ]

    tabla = Table(
        datos_asistencia,
        colWidths=[8 * cm, 8 * cm]
    )

    tabla.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
        ])
    )

    elementos.append(tabla)

    # -----------------------------
    # EVALUACIONES
    # -----------------------------

    elementos.append(
        Paragraph(
            "2. Evaluaciones",
            subtitulo
        )
    )

    evaluaciones = [
        x for x in st.session_state.evaluaciones
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    datos_evaluaciones = [
        ["Fecha", "Tipo", "Evaluación", "Resultado"]
    ]

    for evaluacion in evaluaciones:

        resultado = resultado_evaluacion_texto(
            evaluacion
        )

        datos_evaluaciones.append([
            fecha_texto(evaluacion["fecha"]),
            evaluacion["tipo"],
            evaluacion["nombre"],
            str(resultado),
        ])

    if len(datos_evaluaciones) == 1:
        datos_evaluaciones.append([
            "-",
            "-",
            "Sin evaluaciones registradas",
            "-"
        ])

    tabla = Table(
        datos_evaluaciones,
        colWidths=[2.5 * cm, 4 * cm, 6 * cm, 3 * cm]
    )

    tabla.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )

    elementos.append(tabla)

    # -----------------------------
    # CUATRIMESTRES
    # -----------------------------

    elementos.append(
        Paragraph(
            "3. Calificaciones cuatrimestrales",
            subtitulo
        )
    )

    datos_cuatri = [
        ["Cuatrimestre", "Conceptual", "Numérica"]
    ]

    for cuatri in [1, 2]:

        registro = calificacion_cuatri(
            alumno_id,
            asignacion_id,
            cuatri
        )

        if registro:

            conceptual = registro.get(
                "nota_conceptual",
                "Sin registrar"
            )

            numerica = registro.get(
                "nota_numerica"
            )

            if numerica is None:
                numerica = "Pendiente"

        else:

            conceptual = "Sin registrar"
            numerica = "Pendiente"

        datos_cuatri.append([
            f"{cuatri}° cuatrimestre",
            conceptual,
            str(numerica),
        ])

    final = nota_final(
        alumno_id,
        asignacion_id
    )

    datos_cuatri.append([
        "Nota final",
        "",
        str(final)
        if final is not None
        else "Pendiente"
    ])

    tabla = Table(
        datos_cuatri,
        colWidths=[6 * cm, 5 * cm, 5 * cm]
    )

    tabla.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ])
    )

    elementos.append(tabla)

    # -----------------------------
    # OBSERVACIONES
    # -----------------------------

    elementos.append(
        Paragraph(
            "4. Observaciones",
            subtitulo
        )
    )

    observaciones = [
        x for x in st.session_state.observaciones
        if x["alumno_id"] == alumno_id
        and x["asignacion_id"] == asignacion_id
    ]

    if observaciones:

        for observacion in observaciones:

            texto = (
                f"<b>{fecha_texto(observacion['fecha'])}</b>: "
                f"{observacion['observacion']}"
            )

            elementos.append(
                Paragraph(
                    texto,
                    estilos["BodyText"]
                )
            )

            elementos.append(
                Spacer(1, 5)
            )

    else:

        elementos.append(
            Paragraph(
                "No se registran observaciones.",
                estilos["BodyText"]
            )
        )

    # -----------------------------
    # ALERTAS
    # -----------------------------

    elementos.append(
        Paragraph(
            "5. Alertas de seguimiento",
            subtitulo
        )
    )

    alertas = obtener_alertas_alumno(
        alumno_id,
        asignacion_id
    )

    if alertas:

        for alerta in alertas:

            elementos.append(
                Paragraph(
                    f"<b>{alerta['tipo']} - "
                    f"{alerta['nivel']}</b>: "
                    f"{alerta['mensaje']}",
                    estilos["BodyText"]
                )
            )

            elementos.append(
                Spacer(1, 5)
            )

    else:

        elementos.append(
            Paragraph(
                "No se registran alertas de seguimiento.",
                estilos["BodyText"]
            )
        )

    elementos.append(
        Spacer(1, 25)
    )

    elementos.append(
        Paragraph(
            "Firma docente: ________________________________",
            estilos["BodyText"]
        )
    )

    documento.build(
    elementos,
    onFirstPage=encabezado_pdf,
    onLaterPages=encabezado_pdf,
    )

    buffer.seek(0)

    return buffer.getvalue()


# ============================================================
# INICIALIZAR APP
# ============================================================

inicializar()

st.title("📚 Aula360")
st.caption("Sistema de gestión y seguimiento docente")

modulo = st.sidebar.radio(
    "Menú principal",
    [
        "🏠 Inicio",
        "⚙️ Administración",
        "👥 Alumnos",
        "🗓️ Calendario",
        "🕐 Horarios",
        "📅 Asistencia",
        "📝 Calificaciones",
        "📋 Observaciones",
        "📊 Estadísticas",
    ]
)


# ============================================================
# INICIO
# ============================================================

if modulo == "🏠 Inicio":

    hoy = date.today()

    st.subheader("Inicio")

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Fecha de hoy",
        hoy.strftime("%d/%m/%Y")
    )

    c2.metric(
        "Cursos",
        len(st.session_state.cursos)
    )

    c3.metric(
        "Materias",
        len(st.session_state.materias)
    )

    st.divider()

    st.subheader("📅 Agenda de hoy")

    eventos = eventos_fecha(
        hoy.isoformat()
    )

    if eventos:

        for x in eventos:
            st.info(
                x["tipo"]
                + ": "
                + x["descripcion"]
            )

    else:

        st.success(
            "No hay eventos registrados para hoy."
        )

    st.subheader("🎓 Conmemoración de hoy")

    conmemoraciones = [
        x for x in eventos
        if x["tipo"] == "Conmemoración"
    ]

    if conmemoraciones:

        for x in conmemoraciones:
            st.info(
                x["descripcion"]
            )

    else:

        st.write(
            "No hay una conmemoración registrada para hoy."
        )


# ============================================================
# ADMINISTRACIÓN
# ============================================================

elif modulo == "⚙️ Administración":

    st.subheader("⚙️ Administración")

    tc, tm, ta = st.tabs([
        "Cursos",
        "Materias",
        "Asignaciones"
    ])

    with tc:

        with st.form("agregar_curso"):

            nombre = st.text_input(
                "Nombre del curso"
            )

            if st.form_submit_button(
                "Agregar curso"
            ):

                nombre = nombre.strip()

                if not nombre:

                    st.error(
                        "Ingresá el nombre del curso."
                    )

                elif any(
                    x["nombre"].lower() == nombre.lower()
                    for x in st.session_state.cursos
                ):

                    st.warning(
                        "Ese curso ya existe."
                    )

                else:

                    st.session_state.cursos.append({
                        "id": siguiente_id(
                            st.session_state.cursos
                        ),
                        "nombre": nombre
                    })

                    st.success(
                        "Curso agregado."
                    )

                    st.rerun()

        st.dataframe(
            pd.DataFrame(
                st.session_state.cursos
            ),
            use_container_width=True,
            hide_index=True
        )

        if st.session_state.cursos:

            cid = st.selectbox(
                "Curso a modificar",
                [
                    x["id"]
                    for x in st.session_state.cursos
                ],
                format_func=curso_nombre,
                key="mod_curso"
            )

            nuevo = st.text_input(
                "Nuevo nombre",
                value=curso_nombre(cid),
                key="nuevo_curso"
            )

            if st.button(
                "Guardar modificación",
                key="save_curso"
            ):

                if nuevo.strip():

                    for x in st.session_state.cursos:

                        if x["id"] == cid:
                            x["nombre"] = nuevo.strip()

                    st.rerun()

            borrar = st.selectbox(
                "Curso a eliminar",
                [
                    x["id"]
                    for x in st.session_state.cursos
                ],
                format_func=curso_nombre,
                key="del_curso"
            )

            if st.button(
                "Eliminar curso",
                key="delete_curso"
            ):

                if any(
                    x["curso_id"] == borrar
                    for x in st.session_state.asignaciones
                ):

                    st.error(
                        "No se puede eliminar porque tiene asignaciones."
                    )

                else:

                    st.session_state.cursos = [
                        x for x in st.session_state.cursos
                        if x["id"] != borrar
                    ]

                    st.rerun()

    with tm:

        with st.form("agregar_materia"):

            nombre = st.text_input(
                "Nombre de la materia"
            )

            if st.form_submit_button(
                "Agregar materia"
            ):

                nombre = nombre.strip()

                if not nombre:

                    st.error(
                        "Ingresá el nombre de la materia."
                    )

                elif any(
                    x["nombre"].lower() == nombre.lower()
                    for x in st.session_state.materias
                ):

                    st.warning(
                        "Esa materia ya existe."
                    )

                else:

                    st.session_state.materias.append({
                        "id": siguiente_id(
                            st.session_state.materias
                        ),
                        "nombre": nombre
                    })

                    st.success(
                        "Materia agregada."
                    )

                    st.rerun()

        st.dataframe(
            pd.DataFrame(
                st.session_state.materias
            ),
            use_container_width=True,
            hide_index=True
        )

        if st.session_state.materias:

            mid = st.selectbox(
                "Materia a modificar",
                [
                    x["id"]
                    for x in st.session_state.materias
                ],
                format_func=materia_nombre,
                key="mod_mat"
            )

            nuevo = st.text_input(
                "Nuevo nombre",
                value=materia_nombre(mid),
                key="nuevo_mat"
            )

            if st.button(
                "Guardar modificación",
                key="save_mat"
            ):

                if nuevo.strip():

                    for x in st.session_state.materias:

                        if x["id"] == mid:
                            x["nombre"] = nuevo.strip()

                    st.rerun()

            borrar = st.selectbox(
                "Materia a eliminar",
                [
                    x["id"]
                    for x in st.session_state.materias
                ],
                format_func=materia_nombre,
                key="del_mat"
            )

            if st.button(
                "Eliminar materia",
                key="delete_mat"
            ):

                if any(
                    x["materia_id"] == borrar
                    for x in st.session_state.asignaciones
                ):

                    st.error(
                        "No se puede eliminar porque tiene asignaciones."
                    )

                else:

                    st.session_state.materias = [
                        x for x in st.session_state.materias
                        if x["id"] != borrar
                    ]

                    st.rerun()

    with ta:

        if (
            st.session_state.cursos
            and st.session_state.materias
        ):

            with st.form("agregar_asignacion"):

                cid = st.selectbox(
                    "Curso",
                    [
                        x["id"]
                        for x in st.session_state.cursos
                    ],
                    format_func=curso_nombre
                )

                mid = st.selectbox(
                    "Materia",
                    [
                        x["id"]
                        for x in st.session_state.materias
                    ],
                    format_func=materia_nombre
                )

                if st.form_submit_button(
                    "Crear asignación"
                ):

                    if any(
                        x["curso_id"] == cid
                        and x["materia_id"] == mid
                        for x in st.session_state.asignaciones
                    ):

                        st.warning(
                            "Esa asignación ya existe."
                        )

                    else:

                        st.session_state.asignaciones.append({
                            "id": siguiente_id(
                                st.session_state.asignaciones
                            ),
                            "curso_id": cid,
                            "materia_id": mid
                        })

                        st.rerun()

        datos = [
            {
                "ID": x["id"],
                "Curso": curso_nombre(
                    x["curso_id"]
                ),
                "Materia": materia_nombre(
                    x["materia_id"]
                )
            }
            for x in st.session_state.asignaciones
        ]

        st.dataframe(
            pd.DataFrame(datos),
            use_container_width=True,
            hide_index=True
        )

        if st.session_state.asignaciones:

            aid = st.selectbox(
                "Asignación a eliminar",
                [
                    x["id"]
                    for x in st.session_state.asignaciones
                ],
                format_func=asignacion_nombre,
                key="del_asig"
            )

            if st.button(
                "Eliminar asignación",
                key="delete_asig"
            ):

                if any(
                    x["asignacion_id"] == aid
                    for x in st.session_state.alumnos
                ):

                    st.error(
                        "No se puede eliminar porque tiene alumnos."
                    )

                else:

                    st.session_state.asignaciones = [
                        x for x in st.session_state.asignaciones
                        if x["id"] != aid
                    ]

                    st.rerun()


# ============================================================
# ALUMNOS
# ============================================================

elif modulo == "👥 Alumnos":

    st.subheader("👥 Alumnos")

    if not st.session_state.asignaciones:

        st.warning(
            "No hay asignaciones registradas."
        )

    else:

        aid = st.selectbox(
            "Curso y materia",
            [
                x["id"]
                for x in st.session_state.asignaciones
            ],
            format_func=asignacion_nombre
        )

        a1, a2, a3 = st.tabs([
            "Agregar alumno",
            "Listado",
            "Asistencia"
        ])

        with a1:

            with st.form("agregar_alumno"):

                nombre = st.text_input(
                    "Nombre"
                )

                apellido = st.text_input(
                    "Apellido"
                )

                if st.form_submit_button(
                    "Agregar alumno"
                ):

                    if (
                        nombre.strip()
                        and apellido.strip()
                    ):

                        st.session_state.alumnos.append({
                            "id": siguiente_id(
                                st.session_state.alumnos
                            ),
                            "nombre": nombre.strip(),
                            "apellido": apellido.strip(),
                            "asignacion_id": aid
                        })

                        st.rerun()

                    st.error(
                        "Completá nombre y apellido."
                    )

        with a2:

            datos = [
                {
                    "ID": x["id"],
                    "Apellido": x["apellido"],
                    "Nombre": x["nombre"]
                }
                for x in alumnos_asignacion(aid)
            ]

            st.dataframe(
                pd.DataFrame(datos),
                use_container_width=True,
                hide_index=True
            )

        with a3:

            datos = [
                {
                    "Alumno": alumno_nombre(x["id"]),
                    "Asistencia": (
                        str(
                            porcentaje_asistencia(
                                x["id"],
                                aid
                            )
                        )
                        + "%"
                    )
                }
                for x in alumnos_asignacion(aid)
            ]

            st.dataframe(
                pd.DataFrame(datos),
                use_container_width=True,
                hide_index=True
            )


# ============================================================
# CALENDARIO
# ============================================================

elif modulo == "🗓️ Calendario":

    st.subheader("🗓️ Calendario académico")

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        if st.button("⬅️ Mes anterior"):

            if st.session_state.mes_calendario == 1:

                st.session_state.mes_calendario = 12
                st.session_state.anio_calendario -= 1

            else:

                st.session_state.mes_calendario -= 1

            st.rerun()

    with c2:

        if st.button("Hoy"):

            h = date.today()

            st.session_state.mes_calendario = h.month
            st.session_state.anio_calendario = h.year
            st.session_state.fecha_calendario_seleccionada = h.isoformat()

            st.rerun()

    with c3:

        if st.button("Mes siguiente ➡️"):

            if st.session_state.mes_calendario == 12:

                st.session_state.mes_calendario = 1
                st.session_state.anio_calendario += 1

            else:

                st.session_state.mes_calendario += 1

            st.rerun()

    with c4:

        st.markdown(
            "### "
            + MESES[
                st.session_state.mes_calendario - 1
            ]
            + " "
            + str(
                st.session_state.anio_calendario
            )
        )

    encabezados = [
        "Lunes",
        "Martes",
        "Miércoles",
        "Jueves",
        "Viernes",
        "Sábado",
        "Domingo"
    ]

    cols = st.columns(7)

    for i, nombre in enumerate(encabezados):
        cols[i].markdown(
            "**" + nombre + "**"
        )

    cal = calendar.Calendar(
        firstweekday=0
    )

    for semana in cal.monthdayscalendar(
        st.session_state.anio_calendario,
        st.session_state.mes_calendario
    ):

        cols = st.columns(7)

        for i, dia in enumerate(semana):

            with cols[i]:

                if dia == 0:

                    st.write("")
                    continue

                fecha = date(
                    st.session_state.anio_calendario,
                    st.session_state.mes_calendario,
                    dia
                )

                iso = fecha.isoformat()

                texto = (
                    "📍 "
                    if fecha == date.today()
                    else ""
                ) + str(dia)

                clave = (
                    "dia_"
                    + str(st.session_state.anio_calendario)
                    + "_"
                    + str(st.session_state.mes_calendario)
                    + "_"
                    + str(dia)
                )

                if st.button(
                    texto,
                    key=clave,
                    use_container_width=True
                ):

                    st.session_state.fecha_calendario_seleccionada = iso
                    st.rerun()

                evs = eventos_fecha(iso)

                for ev in evs:

                    st.caption(
                        "• "
                        + ev["tipo"]
                        + ": "
                        + ev["descripcion"]
                    )

    fecha_sel = st.session_state.fecha_calendario_seleccionada

    st.divider()

    st.subheader(
        "📌 Fecha seleccionada: "
        + fecha_texto(fecha_sel)
    )

    evs = eventos_fecha(fecha_sel)

    if not evs:

        st.info(
            "No hay eventos registrados para esta fecha."
        )

    else:

        for ev in evs:

            st.info(
                ev["tipo"]
                + ": "
                + ev["descripcion"]
            )

    ta, tm, te = st.tabs([
        "➕ Agregar",
        "✏️ Modificar",
        "🗑️ Eliminar"
    ])

    with ta:

        v = st.session_state.evento_form_version

        with st.form(
            "evento_nuevo_" + str(v)
        ):

            fecha = st.date_input(
                "Fecha",
                value=datetime.strptime(
                    fecha_sel,
                    "%Y-%m-%d"
                ).date()
            )

            tipo = st.selectbox(
                "Tipo",
                TIPOS_EVENTO
            )

            alcance = st.selectbox(
                "Alcance",
                [
                    "Todas mis clases",
                    "Un curso y materia específicos"
                ]
            )

            aid_evento = None

            if (
                alcance
                == "Un curso y materia específicos"
                and st.session_state.asignaciones
            ):

                aid_evento = st.selectbox(
                    "Curso y materia",
                    [
                        x["id"]
                        for x in st.session_state.asignaciones
                    ],
                    format_func=asignacion_nombre
                )

            descripcion = st.text_area(
                "Descripción / nota"
            )

            afecta = st.checkbox(
                "Afecta el dictado de clases",
                value=True
            )

            if st.form_submit_button(
                "Guardar evento"
            ):

                if not descripcion.strip():

                    st.error(
                        "Ingresá una descripción o nota."
                    )

                elif (
                    alcance
                    == "Un curso y materia específicos"
                    and aid_evento is None
                ):

                    st.error(
                        "Seleccioná el curso y materia."
                    )

                else:

                    st.session_state.eventos_calendario.append({
                        "id": st.session_state.proximo_id_evento,
                        "fecha": fecha.isoformat(),
                        "tipo": tipo,
                        "alcance": alcance,
                        "asignacion_id": aid_evento,
                        "descripcion": descripcion.strip(),
                        "afecta_clases": afecta
                    })

                    st.session_state.proximo_id_evento += 1
                    st.session_state.fecha_calendario_seleccionada = fecha.isoformat()
                    st.session_state.evento_form_version += 1

                    st.rerun()

    with tm:

        if not evs:

            st.info(
                "No hay eventos para modificar."
            )

        else:

            eid = st.selectbox(
                "Evento",
                [x["id"] for x in evs],
                format_func=evento_nombre,
                key="evento_mod"
            )

            ev = next(
                x for x in st.session_state.eventos_calendario
                if x["id"] == eid
            )

            nueva_fecha = st.date_input(
                "Fecha",
                value=datetime.strptime(
                    ev["fecha"],
                    "%Y-%m-%d"
                ).date(),
                key="mod_fecha"
            )

            nuevo_tipo = st.selectbox(
                "Tipo",
                TIPOS_EVENTO,
                index=TIPOS_EVENTO.index(
                    ev["tipo"]
                ),
                key="mod_tipo"
            )

            alcances = [
                "Todas mis clases",
                "Un curso y materia específicos"
            ]

            nuevo_alcance = st.selectbox(
                "Alcance",
                alcances,
                index=alcances.index(
                    ev["alcance"]
                ),
                key="mod_alcance"
            )

            nuevo_aid = None

            if (
                nuevo_alcance
                == "Un curso y materia específicos"
                and st.session_state.asignaciones
            ):

                ids = [
                    x["id"]
                    for x in st.session_state.asignaciones
                ]

                actual = (
                    ev["asignacion_id"]
                    if ev["asignacion_id"] in ids
                    else ids[0]
                )

                nuevo_aid = st.selectbox(
                    "Curso y materia",
                    ids,
                    index=ids.index(actual),
                    format_func=asignacion_nombre,
                    key="mod_aid"
                )

            nueva_desc = st.text_area(
                "Descripción / nota",
                value=ev["descripcion"],
                key="mod_desc"
            )

            nueva_afecta = st.checkbox(
                "Afecta el dictado de clases",
                value=ev["afecta_clases"],
                key="mod_afecta"
            )

            if st.button(
                "Guardar cambios",
                key="save_evento"
            ):

                if nueva_desc.strip():

                    ev["fecha"] = nueva_fecha.isoformat()
                    ev["tipo"] = nuevo_tipo
                    ev["alcance"] = nuevo_alcance
                    ev["asignacion_id"] = nuevo_aid
                    ev["descripcion"] = nueva_desc.strip()
                    ev["afecta_clases"] = nueva_afecta

                    st.session_state.fecha_calendario_seleccionada = (
                        nueva_fecha.isoformat()
                    )

                    st.rerun()

                st.error(
                    "La descripción no puede quedar vacía."
                )

    with te:

        if not evs:

            st.info(
                "No hay eventos para eliminar."
            )

        else:

            eid = st.selectbox(
                "Evento",
                [x["id"] for x in evs],
                format_func=evento_nombre,
                key="evento_del"
            )

            if st.button(
                "Eliminar evento",
                key="delete_evento"
            ):

                st.session_state.eventos_calendario = [
                    x
                    for x in st.session_state.eventos_calendario
                    if x["id"] != eid
                ]

                st.rerun()


# ============================================================
# HORARIOS
# ============================================================

elif modulo == "🕐 Horarios":

    st.subheader("🕐 Horarios")

    tv, ta, tm, te = st.tabs([
        "Vista semanal",
        "Agregar",
        "Modificar",
        "Eliminar"
    ])

    with tv:

        cols = st.columns(5)

        for i, dia in enumerate(DIAS):

            with cols[i]:

                st.markdown(
                    "### " + dia
                )

                hs = sorted(
                    [
                        x
                        for x in st.session_state.horarios
                        if x["dia"] == dia
                    ],
                    key=lambda x: x["hora_inicio"]
                )

                if not hs:

                    st.info(
                        "Sin clases registradas"
                    )

                for h in hs:

                    st.markdown(
                        "**"
                        + asignacion_nombre(
                            h["asignacion_id"]
                        )
                        + "**"
                    )

                    st.caption(
                        "🕐 "
                        + h["hora_inicio"]
                        + " - "
                        + h["hora_fin"]
                    )

    with ta:

        if st.session_state.asignaciones:

            v = st.session_state.horario_form_version

            with st.form(
                "horario_nuevo_" + str(v)
            ):

                dia = st.selectbox(
                    "Día",
                    DIAS
                )

                aid = st.selectbox(
                    "Curso y materia",
                    [
                        x["id"]
                        for x in st.session_state.asignaciones
                    ],
                    format_func=asignacion_nombre
                )

                inicio = st.time_input(
                    "Hora de inicio",
                    value=time(15, 30)
                )

                fin = st.time_input(
                    "Hora de finalización",
                    value=time(17, 20)
                )

                if st.form_submit_button(
                    "Guardar horario"
                ):

                    if fin <= inicio:

                        st.error(
                            "La hora de finalización debe ser posterior a la de inicio."
                        )

                    elif horario_colisiona(
                        dia,
                        inicio,
                        fin
                    ):

                        st.error(
                            "Existe otro horario que se superpone en ese día."
                        )

                    else:

                        st.session_state.horarios.append({
                            "id": st.session_state.proximo_id_horario,
                            "asignacion_id": aid,
                            "dia": dia,
                            "hora_inicio": inicio.strftime("%H:%M"),
                            "hora_fin": fin.strftime("%H:%M")
                        })

                        st.session_state.proximo_id_horario += 1
                        st.session_state.horario_form_version += 1

                        st.rerun()

        else:

            st.warning(
                "Primero creá una asignación."
            )

    with tm:

        if st.session_state.horarios:

            hid = st.selectbox(
                "Horario",
                [
                    x["id"]
                    for x in st.session_state.horarios
                ],
                format_func=horario_nombre,
                key="mod_horario"
            )

            h = next(
                x
                for x in st.session_state.horarios
                if x["id"] == hid
            )

            dia = st.selectbox(
                "Día",
                DIAS,
                index=DIAS.index(h["dia"]),
                key="mod_h_dia"
            )

            ids = [
                x["id"]
                for x in st.session_state.asignaciones
            ]

            aid = st.selectbox(
                "Curso y materia",
                ids,
                index=ids.index(
                    h["asignacion_id"]
                ),
                format_func=asignacion_nombre,
                key="mod_h_aid"
            )

            inicio = st.time_input(
                "Hora de inicio",
                value=datetime.strptime(
                    h["hora_inicio"],
                    "%H:%M"
                ).time(),
                key="mod_h_inicio"
            )

            fin = st.time_input(
                "Hora de finalización",
                value=datetime.strptime(
                    h["hora_fin"],
                    "%H:%M"
                ).time(),
                key="mod_h_fin"
            )

            if st.button(
                "Guardar cambios",
                key="save_horario"
            ):

                if fin <= inicio:

                    st.error(
                        "La hora de finalización debe ser posterior a la de inicio."
                    )

                elif horario_colisiona(
                    dia,
                    inicio,
                    fin,
                    excluir_id=hid
                ):

                    st.error(
                        "Existe otro horario que se superpone."
                    )

                else:

                    h["dia"] = dia
                    h["asignacion_id"] = aid
                    h["hora_inicio"] = inicio.strftime("%H:%M")
                    h["hora_fin"] = fin.strftime("%H:%M")

                    st.rerun()

    with te:

        if st.session_state.horarios:

            hid = st.selectbox(
                "Horario",
                [
                    x["id"]
                    for x in st.session_state.horarios
                ],
                format_func=horario_nombre,
                key="del_horario"
            )

            if st.button(
                "Eliminar horario",
                key="delete_horario"
            ):

                st.session_state.horarios = [
                    x
                    for x in st.session_state.horarios
                    if x["id"] != hid
                ]

                st.rerun()


# ============================================================
# ASISTENCIA
# ============================================================

elif modulo == "📅 Asistencia":

    st.subheader("📅 Asistencia")

    if st.session_state.asignaciones:

        aid = st.selectbox(
            "Curso y materia",
            [
                x["id"]
                for x in st.session_state.asignaciones
            ],
            format_func=asignacion_nombre
        )

        fecha = st.date_input(
            "Fecha",
            value=date.today()
        )

        iso = fecha.isoformat()

        for ev in eventos_fecha(iso):

            st.info(
                ev["tipo"]
                + ": "
                + ev["descripcion"]
            )

        dia = (
            DIAS[fecha.weekday()]
            if fecha.weekday() < 5
            else None
        )

        if (
            dia is not None
            and any(
                x["dia"] == dia
                and x["asignacion_id"] == aid
                for x in st.session_state.horarios
            )
        ):

            st.success(
                "Hay una clase registrada en el horario."
            )

        else:

            st.warning(
                "No hay una clase registrada en el horario para esta fecha."
            )

        if hay_suspension(iso, aid):

            st.error(
                "El calendario indica que esta fecha afecta el dictado de clases."
            )

        opciones = ["Sin registrar", "Presente", "Ausente", , "Tardanza" , "Justificado"]

        with st.form(f"form_asistencia_{aid}_{iso}"):
            nuevos = {}
        
            for alumno in alumnos_asignacion(aid):
                reg = asistencia_existente(alumno["id"], aid, iso)
                actual = reg["estado"] if reg else "Sin registrar"
        
                nuevos[alumno["id"]] = st.selectbox(
                    alumno_nombre(alumno["id"]),
                    opciones,
                    index=opciones.index(actual),
                    key=f"as_{alumno['id']}_{iso}_{aid}",
                )
        
            guardar = st.form_submit_button("Guardar asistencia")
        
        if guardar:
            for alumno_id, estado in nuevos.items():
                reg = asistencia_existente(alumno_id, aid, iso)
        
                if estado == "Sin registrar":
                    if reg:
                        st.session_state.asistencias.remove(reg)
                elif reg:
                    reg["estado"] = estado
                else:
                    st.session_state.asistencias.append({
                        "id": siguiente_id(st.session_state.asistencias),
                        "alumno_id": alumno_id,
                        "asignacion_id": aid,
                        "fecha": iso,
                        "estado": estado,
                    })
        
            st.success("Asistencia guardada.")


# ============================================================
# CALIFICACIONES
# ============================================================

elif modulo == "📝 Calificaciones":

    st.subheader("📝 Calificaciones")

    if st.session_state.asignaciones:

        aid = st.selectbox(
            "Curso y materia",
            [
                x["id"]
                for x in st.session_state.asignaciones
            ],
            format_func=asignacion_nombre
        )

        te, tc, tf = st.tabs([
            "Evaluaciones",
            "Cuatrimestres",
            "Nota final"
        ])

        # ====================================================
        # EVALUACIONES
        # ====================================================

        with te:

            als = alumnos_asignacion(aid)

            if als:

                st.markdown(
                    "### ➕ Registrar evaluación"
                )

                with st.form(
                    "nueva_evaluacion"
                ):

                    al = st.selectbox(
                        "Alumno",
                        [
                            x["id"]
                            for x in als
                        ],
                        format_func=alumno_nombre
                    )

                    tipo = st.selectbox(
                        "Tipo",
                        TIPOS_EVALUACION
                    )

                    fecha = st.date_input(
                        "Fecha",
                        value=date.today()
                    )

                    nombre = st.text_input(
                        "Nombre / tema"
                    )

                    if tipo == "Revisión de carpeta":

                        st.info(
                            "📁 La revisión de carpeta se registra "
                            "como estado conceptual y no lleva nota numérica."
                        )

                        resultado = st.selectbox(
                            "Estado de la carpeta",
                            [
                                "Completa",
                                "Incompleta"
                            ]
                        )

                    else:

                        resultado = st.selectbox(
                            "Nota",
                            [
                                "Sin registrar",
                                1, 2, 3, 4, 5,
                                6, 7, 8, 9, 10
                            ]
                        )

                        if resultado == "Sin registrar":
                            resultado = None

                    if st.form_submit_button(
                        "Registrar evaluación"
                    ):

                        if not nombre.strip():

                            st.error(
                                "Ingresá el nombre o tema."
                            )

                        else:

                            st.session_state.evaluaciones.append({
                                "id": siguiente_id(
                                    st.session_state.evaluaciones
                                ),
                                "alumno_id": al,
                                "asignacion_id": aid,
                                "tipo": tipo,
                                "fecha": fecha.isoformat(),
                                "nombre": nombre.strip(),
                                "resultado": resultado
                            })

                            st.success(
                                "Evaluación registrada correctamente."
                            )

                            st.rerun()

                # =================================================
                # LISTADO
                # =================================================

                st.markdown(
                    "### 📋 Evaluaciones registradas"
                )

                evaluaciones_asignacion = [
                    x
                    for x in st.session_state.evaluaciones
                    if x["asignacion_id"] == aid
                ]

                datos = []

                for x in evaluaciones_asignacion:

                    datos.append({
                        "ID": x["id"],
                        "Alumno": alumno_nombre(
                            x["alumno_id"]
                        ),
                        "Fecha": fecha_texto(
                            x["fecha"]
                        ),
                        "Tipo": x["tipo"],
                        "Evaluación": x["nombre"],
                        "Resultado": resultado_evaluacion_texto(x)
                    })

                if datos:

                    st.dataframe(
                        pd.DataFrame(datos),
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.info(
                        "No hay evaluaciones registradas."
                    )

                # =================================================
                # MODIFICAR / ELIMINAR
                # =================================================

                if evaluaciones_asignacion:

                    st.divider()

                    st.markdown(
                        "### ✏️ Modificar o 🗑️ eliminar evaluación"
                    )

                    opciones_evaluaciones = {
                        x["id"]: (
                            f'{alumno_nombre(x["alumno_id"])} — '
                            f'{fecha_texto(x["fecha"])} — '
                            f'{x["tipo"]} — '
                            f'{x["nombre"]}'
                        )
                        for x in evaluaciones_asignacion
                    }

                    evaluacion_id = st.selectbox(
                        "Evaluación",
                        list(opciones_evaluaciones.keys()),
                        format_func=lambda x: opciones_evaluaciones[x],
                        key="evaluacion_seleccionada"
                    )

                    evaluacion = evaluacion_por_id(
                        evaluacion_id
                    )

                    if evaluacion:

                        col_mod, col_del = st.columns(2)

                        with col_mod:

                            st.markdown(
                                "#### ✏️ Modificar evaluación"
                            )

                            with st.form(
                                "form_modificar_evaluacion"
                            ):

                                alumnos_ids = [
                                    x["id"]
                                    for x in als
                                ]

                                alumno_mod = st.selectbox(
                                    "Alumno",
                                    alumnos_ids,
                                    index=alumnos_ids.index(
                                        evaluacion["alumno_id"]
                                    ),
                                    format_func=alumno_nombre,
                                    key="mod_eval_alumno"
                                )

                                tipo_mod = st.selectbox(
                                    "Tipo",
                                    TIPOS_EVALUACION,
                                    index=TIPOS_EVALUACION.index(
                                        evaluacion["tipo"]
                                    ),
                                    key="mod_eval_tipo"
                                )

                                fecha_mod = st.date_input(
                                    "Fecha",
                                    value=datetime.strptime(
                                        evaluacion["fecha"],
                                        "%Y-%m-%d"
                                    ).date(),
                                    key="mod_eval_fecha"
                                )

                                nombre_mod = st.text_input(
                                    "Nombre / tema",
                                    value=evaluacion["nombre"],
                                    key="mod_eval_nombre"
                                )

                                if tipo_mod == "Revisión de carpeta":

                                    st.info(
                                        "📁 Esta evaluación se guardará "
                                        "como estado conceptual."
                                    )

                                    estados_carpeta = [
                                        "Completa",
                                        "Incompleta"
                                    ]

                                    resultado_mod = st.selectbox(
                                        "Estado de la carpeta",
                                        estados_carpeta,
                                        index=(
                                            estados_carpeta.index(
                                                evaluacion["resultado"]
                                            )
                                            if evaluacion.get("resultado")
                                            in estados_carpeta
                                            else 0
                                        ),
                                        key="mod_eval_resultado_carpeta"
                                    )

                                else:

                                    opciones_nota = [
                                        "Sin registrar",
                                        1, 2, 3, 4, 5,
                                        6, 7, 8, 9, 10
                                    ]

                                    resultado_actual = (
                                        evaluacion.get("resultado")
                                        if evaluacion.get("resultado")
                                        is not None
                                        else "Sin registrar"
                                    )

                                    resultado_mod = st.selectbox(
                                        "Nota",
                                        opciones_nota,
                                        index=opciones_nota.index(
                                            resultado_actual
                                        ),
                                        key="mod_eval_resultado"
                                    )

                                    if resultado_mod == "Sin registrar":
                                        resultado_mod = None

                                guardar_modificacion = st.form_submit_button(
                                    "Guardar cambios"
                                )

                                if guardar_modificacion:

                                    if not nombre_mod.strip():

                                        st.error(
                                            "Ingresá el nombre o tema."
                                        )

                                    else:

                                        evaluacion["alumno_id"] = alumno_mod
                                        evaluacion["tipo"] = tipo_mod
                                        evaluacion["fecha"] = fecha_mod.isoformat()
                                        evaluacion["nombre"] = nombre_mod.strip()
                                        evaluacion["resultado"] = resultado_mod

                                        st.success(
                                            "Evaluación modificada correctamente."
                                        )

                                        st.rerun()

                        with col_del:

                            st.markdown(
                                "#### 🗑️ Eliminar evaluación"
                            )

                            st.warning(
                                "La eliminación es permanente para esta sesión de Aula360."
                            )

                            confirmar_eliminacion = st.checkbox(
                                "Confirmo que quiero eliminar esta evaluación.",
                                key="confirmar_eliminacion_evaluacion"
                            )

                            if st.button(
                                "🗑️ Eliminar evaluación",
                                key="eliminar_evaluacion"
                            ):

                                if not confirmar_eliminacion:

                                    st.error(
                                        "Marcá la casilla de confirmación antes de eliminar."
                                    )

                                else:

                                    st.session_state.evaluaciones = [
                                        x
                                        for x in st.session_state.evaluaciones
                                        if x["id"] != evaluacion_id
                                    ]

                                    st.success(
                                        "Evaluación eliminada correctamente."
                                    )

                                    st.rerun()

            else:

                st.info(
                    "No hay alumnos registrados en esta asignación."
                )

        # ====================================================
        # CUATRIMESTRES
        # ====================================================

        with tc:

            cuatri = st.selectbox(
                "Cuatrimestre",
                [1, 2],
                key="cuatri"
            )

            for al in alumnos_asignacion(aid):

                reg = calificacion_cuatri(
                    al["id"],
                    aid,
                    cuatri
                )

                conceptual_actual = (
                    reg["nota_conceptual"]
                    if reg
                    else "Sin registrar"
                )

                numerica_actual = (
                    reg["nota_numerica"]
                    if reg
                    else "Sin registrar"
                )

                st.markdown(
                    "#### "
                    + alumno_nombre(al["id"])
                )

                conceptual = st.selectbox(
                    "Nota conceptual",
                    CONCEPTUALES,
                    index=CONCEPTUALES.index(
                        conceptual_actual
                    ),
                    key=(
                        "c_"
                        + str(al["id"])
                        + "_"
                        + str(cuatri)
                        + "_"
                        + str(aid)
                    )
                )

                opciones = [
                    "Sin registrar",
                    1, 2, 3, 4, 5,
                    6, 7, 8, 9, 10
                ]

                numerica = st.selectbox(
                    "Nota numérica",
                    opciones,
                    index=opciones.index(
                        numerica_actual
                    ),
                    key=(
                        "n_"
                        + str(al["id"])
                        + "_"
                        + str(cuatri)
                        + "_"
                        + str(aid)
                    )
                )

                if st.button(
                    "Guardar calificación",
                    key=(
                        "g_"
                        + str(al["id"])
                        + "_"
                        + str(cuatri)
                        + "_"
                        + str(aid)
                    )
                ):

                    valor = (
                        None
                        if numerica == "Sin registrar"
                        else numerica
                    )

                    if reg:

                        reg["nota_conceptual"] = conceptual
                        reg["nota_numerica"] = valor

                    else:

                        st.session_state.calificaciones_cuatrimestre.append({
                            "alumno_id": al["id"],
                            "asignacion_id": aid,
                            "cuatrimestre": cuatri,
                            "nota_conceptual": conceptual,
                            "nota_numerica": valor
                        })

                    st.rerun()

        # ====================================================
        # NOTA FINAL
        # ====================================================

        with tf:

            datos = []

            for al in alumnos_asignacion(aid):

                r1 = calificacion_cuatri(
                    al["id"],
                    aid,
                    1
                )

                r2 = calificacion_cuatri(
                    al["id"],
                    aid,
                    2
                )

                n1 = (
                    r1["nota_numerica"]
                    if r1
                    else None
                )

                n2 = (
                    r2["nota_numerica"]
                    if r2
                    else None
                )

                nf = nota_final(
                    al["id"],
                    aid
                )

                datos.append({
                    "Alumno": alumno_nombre(
                        al["id"]
                    ),
                    "1° cuatrimestre": (
                        n1
                        if n1 is not None
                        else "Pendiente"
                    ),
                    "2° cuatrimestre": (
                        n2
                        if n2 is not None
                        else "Pendiente"
                    ),
                    "Nota final": (
                        nf
                        if nf is not None
                        else "Pendiente"
                    )
                })

            st.dataframe(
                pd.DataFrame(datos),
                use_container_width=True,
                hide_index=True
            )


# ============================================================
# OBSERVACIONES
# ============================================================

elif modulo == "📋 Observaciones":

    st.subheader("📋 Observaciones")

    if st.session_state.asignaciones:

        aid = st.selectbox(
            "Curso y materia",
            [
                x["id"]
                for x in st.session_state.asignaciones
            ],
            format_func=asignacion_nombre
        )

        als = alumnos_asignacion(aid)

        if als:

            with st.form(
                "nueva_observacion"
            ):

                al = st.selectbox(
                    "Alumno",
                    [
                        x["id"]
                        for x in als
                    ],
                    format_func=alumno_nombre
                )

                fecha = st.date_input(
                    "Fecha",
                    value=date.today()
                )

                texto = st.text_area(
                    "Observación"
                )

                if st.form_submit_button(
                    "Guardar observación"
                ):

                    if texto.strip():

                        st.session_state.observaciones.append({
                            "id": st.session_state.proximo_id_observacion,
                            "alumno_id": al,
                            "asignacion_id": aid,
                            "fecha": fecha.isoformat(),
                            "observacion": texto.strip()
                        })

                        st.session_state.proximo_id_observacion += 1

                        st.rerun()

                    st.error(
                        "Ingresá una observación."
                    )

            datos = [
                {
                    "Alumno": alumno_nombre(
                        x["alumno_id"]
                    ),
                    "Fecha": fecha_texto(
                        x["fecha"]
                    ),
                    "Observación": x["observacion"]
                }
                for x in st.session_state.observaciones
                if x["asignacion_id"] == aid
            ]

            st.dataframe(
                pd.DataFrame(datos),
                use_container_width=True,
                hide_index=True
            )


# ============================================================
# INFORMES Y SEGUIMIENTO
# ============================================================

elif modulo == "📊 Estadísticas":

    st.subheader(
        "📊 Informes y seguimiento"
    )

    if not st.session_state.asignaciones:

        st.warning(
            "No hay cursos y materias registrados."
        )

    else:

        pestaña_individual, pestaña_curso, pestaña_alertas = st.tabs([
            "👤 Informe individual",
            "📊 Informe general",
            "⚠️ Alertas"
        ])

        # =====================================================
        # INFORME INDIVIDUAL
        # =====================================================

        with pestaña_individual:

            st.markdown(
                "### 👤 Informe individual del alumno"
            )

            aid = st.selectbox(
                "Curso y materia",
                [
                    x["id"]
                    for x in st.session_state.asignaciones
                ],
                format_func=asignacion_nombre,
                key="informe_individual_asignacion"
            )

            alumnos = alumnos_asignacion(aid)

            if not alumnos:

                st.info(
                    "No hay alumnos registrados en esta asignación."
                )

            else:

                alumno_id = st.selectbox(
                    "Alumno",
                    [
                        x["id"]
                        for x in alumnos
                    ],
                    format_func=alumno_nombre,
                    key="informe_individual_alumno"
                )

                alumno = next(
                    x
                    for x in alumnos
                    if x["id"] == alumno_id
                )

                st.divider()

                col1, col2, col3, col4 = st.columns(4)

                porcentaje = porcentaje_asistencia(
                    alumno_id,
                    aid
                )

                nf = nota_final(
                    alumno_id,
                    aid
                )

                alertas = obtener_alertas_alumno(
                    alumno_id,
                    aid
                )

                registros = [
                    x
                    for x in st.session_state.asistencias
                    if x["alumno_id"] == alumno_id
                    and x["asignacion_id"] == aid
                ]

                col1.metric(
                    "Asistencia",
                    f"{porcentaje}%"
                )

                col2.metric(
                    "Registros de asistencia",
                    len(registros)
                )

                col3.metric(
                    "Nota final",
                    nf
                    if nf is not None
                    else "Pendiente"
                )

                col4.metric(
                    "Alertas",
                    len(alertas)
                )

                # -----------------------------
                # ASISTENCIA
                # -----------------------------

                st.markdown(
                    "### 📅 Asistencia"
                )

                presentes = sum(
                    1
                    for x in registros
                    if x["estado"] == "presente"
                )

                ausentes = sum(
                    1
                    for x in registros
                    if x["estado"] == "ausente"
                )

                justificados = sum(
                    1
                    for x in registros
                    if x["estado"] == "justificado"
                )

                st.dataframe(
                    pd.DataFrame([
                        {
                            "Presente": presentes,
                            "Ausente": ausentes,
                            "Justificado": justificados,
                            "Porcentaje": f"{porcentaje}%"
                        }
                    ]),
                    use_container_width=True,
                    hide_index=True
                )

                # -----------------------------
                # CALIFICACIONES
                # -----------------------------

                st.markdown(
                    "### 📝 Calificaciones"
                )

                datos_notas = []

                for cuatri in [1, 2]:

                    registro = calificacion_cuatri(
                        alumno_id,
                        aid,
                        cuatri
                    )

                    if registro:

                        datos_notas.append({
                            "Cuatrimestre": f"{cuatri}°",
                            "Conceptual": registro.get(
                                "nota_conceptual",
                                "Sin registrar"
                            ),
                            "Numérica": (
                                registro.get(
                                    "nota_numerica"
                                )
                                if registro.get(
                                    "nota_numerica"
                                ) is not None
                                else "Pendiente"
                            )
                        })

                    else:

                        datos_notas.append({
                            "Cuatrimestre": f"{cuatri}°",
                            "Conceptual": "Sin registrar",
                            "Numérica": "Pendiente"
                        })

                datos_notas.append({
                    "Cuatrimestre": "Final",
                    "Conceptual": "",
                    "Numérica": (
                        nf
                        if nf is not None
                        else "Pendiente"
                    )
                })

                st.dataframe(
                    pd.DataFrame(datos_notas),
                    use_container_width=True,
                    hide_index=True
                )

                # -----------------------------
                # EVALUACIONES
                # -----------------------------

                st.markdown(
                    "### 📚 Evaluaciones"
                )

                evaluaciones = [
                    x
                    for x in st.session_state.evaluaciones
                    if x["alumno_id"] == alumno_id
                    and x["asignacion_id"] == aid
                ]

                if evaluaciones:

                    datos_evaluaciones = []

                    for x in evaluaciones:

                        datos_evaluaciones.append({
                            "Fecha": fecha_texto(
                                x["fecha"]
                            ),
                            "Tipo": x["tipo"],
                            "Evaluación": x["nombre"],
                            "Resultado": resultado_evaluacion_texto(x)
                        })

                    st.dataframe(
                        pd.DataFrame(
                            datos_evaluaciones
                        ),
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.info(
                        "No hay evaluaciones registradas."
                    )

                # -----------------------------
                # OBSERVACIONES
                # -----------------------------

                st.markdown(
                    "### 📋 Observaciones"
                )

                observaciones = [
                    x
                    for x in st.session_state.observaciones
                    if x["alumno_id"] == alumno_id
                    and x["asignacion_id"] == aid
                ]

                if observaciones:

                    for x in observaciones:

                        st.write(
                            f"**{fecha_texto(x['fecha'])}:** "
                            f"{x['observacion']}"
                        )

                else:

                    st.info(
                        "No hay observaciones registradas."
                    )

                # -----------------------------
                # SEGUIMIENTO
                # -----------------------------

                st.markdown(
                    "### ⚠️ Seguimiento"
                )

                if alertas:

                    for alerta in alertas:

                        if alerta["nivel"] == "Alta":

                            st.error(
                                f"**{alerta['tipo']}** — "
                                f"{alerta['mensaje']}"
                            )

                        else:

                            st.warning(
                                f"**{alerta['tipo']}** — "
                                f"{alerta['mensaje']}"
                            )

                else:

                    st.success(
                        "No se detectaron alertas de seguimiento."
                    )

                st.divider()

                pdf = generar_pdf_alumno(
                    alumno_id,
                    aid
                )

                nombre_pdf = (
                    "informe_"
                    + alumno["apellido"].replace(
                        " ",
                        "_"
                    )
                    + "_"
                    + alumno["nombre"].replace(
                        " ",
                        "_"
                    )
                    + ".pdf"
                )

                st.download_button(
                    label="📥 Descargar informe individual PDF",
                    data=pdf,
                    file_name=nombre_pdf,
                    mime="application/pdf"
                )

        # =====================================================
        # INFORME GENERAL
        # =====================================================

        with pestaña_curso:

            st.markdown(
                "### 📊 Informe general del curso"
            )

            aid = st.selectbox(
                "Curso y materia",
                [
                    x["id"]
                    for x in st.session_state.asignaciones
                ],
                format_func=asignacion_nombre,
                key="informe_general_asignacion"
            )

            alumnos = alumnos_asignacion(aid)

            if not alumnos:

                st.info(
                    "No hay alumnos registrados."
                )

            else:

                porcentajes = [
                    porcentaje_asistencia(
                        x["id"],
                        aid
                    )
                    for x in alumnos
                    if porcentaje_asistencia(
                        x["id"],
                        aid
                    ) > 0
                ]

                asistencia_promedio = (
                    round(
                        sum(porcentajes)
                        / len(porcentajes),
                        1
                    )
                    if porcentajes
                    else 0
                )

                notas = []

                for alumno in alumnos:

                    nf = nota_final(
                        alumno["id"],
                        aid
                    )

                    if nf is not None:
                        notas.append(nf)

                promedio_general = (
                    round(
                        sum(notas)
                        / len(notas),
                        2
                    )
                    if notas
                    else 0
                )

                cantidad_alertas = 0
                alumnos_atencion = 0

                for alumno in alumnos:

                    alertas = obtener_alertas_alumno(
                        alumno["id"],
                        aid
                    )

                    cantidad_alertas += len(alertas)

                    if any(
                        x["nivel"] == "Alta"
                        for x in alertas
                    ):
                        alumnos_atencion += 1

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Alumnos",
                    len(alumnos)
                )

                c2.metric(
                    "Asistencia promedio",
                    f"{asistencia_promedio}%"
                )

                c3.metric(
                    "Promedio de notas",
                    promedio_general
                    if notas
                    else "Sin datos"
                )

                c4.metric(
                    "Requieren atención",
                    alumnos_atencion
                )

                st.divider()

                st.markdown(
                    "### 📋 Situación de los alumnos"
                )

                datos = []

                for alumno in alumnos:

                    porcentaje = porcentaje_asistencia(
                        alumno["id"],
                        aid
                    )

                    nf = nota_final(
                        alumno["id"],
                        aid
                    )

                    alertas = obtener_alertas_alumno(
                        alumno["id"],
                        aid
                    )

                    if any(
                        x["nivel"] == "Alta"
                        for x in alertas
                    ):

                        estado = "🔴 Requiere atención"

                    elif alertas:

                        estado = "🟡 En seguimiento"

                    else:

                        estado = "🟢 Sin alertas"

                    datos.append({
                        "Alumno": alumno_nombre(
                            alumno["id"]
                        ),
                        "Asistencia": (
                            f"{porcentaje}%"
                            if porcentaje > 0
                            else "Sin registros"
                        ),
                        "Nota final": (
                            nf
                            if nf is not None
                            else "Pendiente"
                        ),
                        "Alertas": len(alertas),
                        "Estado": estado
                    })

                df_curso = pd.DataFrame(
                    datos
                )

                st.dataframe(
                    df_curso,
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown(
                    "### 📈 Distribución de situaciones"
                )

                distribucion = {
                    "Requiere atención": 0,
                    "En seguimiento": 0,
                    "Sin alertas": 0
                }

                for alumno in alumnos:

                    estado = obtener_estado_alumno(
                        alumno["id"],
                        aid
                    )

                    if estado == "Requiere atención":

                        distribucion[
                            "Requiere atención"
                        ] += 1

                    elif estado == "En seguimiento":

                        distribucion[
                            "En seguimiento"
                        ] += 1

                    else:

                        distribucion[
                            "Sin alertas"
                        ] += 1

                st.bar_chart(
                    pd.DataFrame({
                        "Cantidad de alumnos":
                            distribucion
                    })
                )

        # =====================================================
        # ALERTAS
        # =====================================================

        with pestaña_alertas:

            st.markdown(
                "### ⚠️ Alertas de seguimiento"
            )

            aid = st.selectbox(
                "Curso y materia",
                [
                    x["id"]
                    for x in st.session_state.asignaciones
                ],
                format_func=asignacion_nombre,
                key="alertas_asignacion"
            )

            alumnos = alumnos_asignacion(aid)

            todas_alertas = []

            for alumno in alumnos:

                alertas = obtener_alertas_alumno(
                    alumno["id"],
                    aid
                )

                for alerta in alertas:

                    todas_alertas.append({
                        "Alumno": alumno_nombre(
                            alumno["id"]
                        ),
                        "Tipo": alerta["tipo"],
                        "Nivel": alerta["nivel"],
                        "Situación": alerta["mensaje"]
                    })

            if not todas_alertas:

                st.success(
                    "No hay alertas registradas."
                )

            else:

                st.write(
                    f"Se detectaron "
                    f"**{len(todas_alertas)}** "
                    f"situaciones para seguimiento."
                )

                df_alertas = pd.DataFrame(
                    todas_alertas
                )

                st.dataframe(
                    df_alertas,
                    use_container_width=True,
                    hide_index=True
                )

                st.divider()

                st.markdown(
                    "### 🔴 Alertas que requieren atención"
                )

                alertas_altas = [
                    x
                    for x in todas_alertas
                    if x["Nivel"] == "Alta"
                ]

                if alertas_altas:

                    for alerta in alertas_altas:

                        st.error(
                            f"**{alerta['Alumno']}** — "
                            f"{alerta['Tipo']}: "
                            f"{alerta['Situación']}"
                        )

                else:

                    st.success(
                        "No hay alertas de nivel alto."
                    )
