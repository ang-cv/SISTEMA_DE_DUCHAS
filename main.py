# main.py
import sys
import traceback
from datetime import datetime
import pymysql
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QLineEdit, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QGridLayout,
    QDialog, QDialogButtonBox, QSpinBox
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

from config import MYSQL_CONFIG



# CONEXIÓN Y BASE DE DATOS

def get_db_connection():
    return pymysql.connect(**MYSQL_CONFIG)

def init_mysql_db():
    try:
        conn = pymysql.connect(
            host=MYSQL_CONFIG['host'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['MYSQL'],
            port=MYSQL_CONFIG['port'],
            charset=MYSQL_CONFIG['charset']
        )
        cursor = conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS duchas_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.close()

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cabinas (
                id_cabina TINYINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
                nombre VARCHAR(20) NOT NULL UNIQUE
            ) ENGINE=InnoDB
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS historial (
                id INT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
                id_cabina TINYINT UNSIGNED NOT NULL,
                nombre_usuario VARCHAR(50) NOT NULL DEFAULT 'Anónimo',
                inicio DATETIME NOT NULL,
                fin DATETIME,
                minutos SMALLINT UNSIGNED NOT NULL,
                monto DECIMAL(6,2) NOT NULL,
                metodo ENUM('Efectivo','Yape','Plin','Tarjeta') NOT NULL,
                referencia CHAR(4) NULL,
                fecha DATE NOT NULL DEFAULT (CURDATE()),
                FOREIGN KEY (id_cabina) REFERENCES cabinas(id_cabina) ON DELETE CASCADE
            ) ENGINE=InnoDB
        """)

        cursor.execute("SELECT COUNT(*) FROM cabinas")
        if cursor.fetchone()[0] == 0:
            for i in range(1, 5):
                cursor.execute("INSERT INTO cabinas (nombre) VALUES (%s)", (f"Cabina {i}",))
        conn.commit()
        conn.close()
    except Exception as e:
        raise Exception(f"Error al inicializar la base de datos: {e}")


TARIFA = 0.25  # 20 minutos = S/. 5.00

def get_cabinas():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id_cabina, nombre FROM cabinas ORDER BY id_cabina")
    data = cursor.fetchall()
    conn.close()
    return data

def ducha_activa(id_cabina):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, inicio FROM historial WHERE id_cabina = %s AND fin IS NULL", (id_cabina,))
    row = cursor.fetchone()
    conn.close()
    return row

def iniciar_ducha(id_cabina, nombre_usuario, minutos):
    if ducha_activa(id_cabina):
        return False
    monto = round(minutos * TARIFA, 2)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO historial (id_cabina, nombre_usuario, inicio, minutos, monto, metodo) VALUES (%s, %s, %s, %s, %s, %s)",
        (id_cabina, nombre_usuario, datetime.now(), minutos, monto, 'Efectivo')
    )
    conn.commit()
    conn.close()
    return True

def finalizar_ducha(id_cabina, metodo, referencia=None):
    ducha = ducha_activa(id_cabina)
    if not ducha:
        return None

    id_hist, inicio = ducha
    fin = datetime.now()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE historial 
        SET fin = %s, metodo = %s, referencia = %s 
        WHERE id = %s
    """, (fin, metodo, referencia, id_hist))
    conn.commit()
    conn.close()
    return True

def get_reporte_hoy():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.nombre, h.nombre_usuario, h.inicio, h.fin, h.minutos, h.monto, h.metodo, h.referencia
        FROM historial h
        JOIN cabinas c ON h.id_cabina = c.id_cabina
        WHERE h.fecha = CURDATE()
        ORDER BY h.inicio DESC
    """)
    data = cursor.fetchall()
    conn.close()
    return data

def get_total_hoy():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT SUM(monto) FROM historial WHERE fecha = CURDATE()")
    total = cursor.fetchone()[0] or 0.0
    conn.close()
    return total


# DIÁLOGOS

class IniciarDuchaDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("  Iniciar Ducha ")
        self.setFixedSize(360, 200)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(" Nombre:", styleSheet="font-weight: bold; color: #29b6f6;"))
        self.nombre_input = QLineEdit()
        self.nombre_input.setPlaceholderText("Ej. Juan Pérez")
        layout.addWidget(self.nombre_input)
        layout.addWidget(QLabel(" Minutos (20 min = S/. 5.00):", styleSheet="font-weight: bold; color: #29b6f6;"))
        self.minutos_spin = QSpinBox()
        self.minutos_spin.setRange(1, 60)
        self.minutos_spin.setValue(20)
        layout.addWidget(self.minutos_spin)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Aceptar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_data(self):
        nombre = self.nombre_input.text().strip() or "Anónimo"
        minutos = self.minutos_spin.value()
        return nombre, minutos

class CobrarDialog(QDialog):
    def __init__(self, monto, parent=None):
        super().__init__(parent)
        self.setWindowTitle(" 💰 Cobrar Pago ")
        self.setFixedSize(360, 200)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Total: <b>S/. {monto:.2f}</b>", styleSheet="font-size: 14pt; font-weight: bold; color: #64ffda;"))
        layout.addWidget(QLabel("Método:", styleSheet="font-weight: bold; color: #29b6f6;"))
        self.metodo = QComboBox()
        self.metodo.addItems(["Efectivo", "Yape", "Plin", "Tarjeta"])
        layout.addWidget(self.metodo)
        self.ref_label = QLabel("📱 Últimos 4 dígitos:")
        self.ref_input = QLineEdit()
        self.ref_input.setMaxLength(4)
        self.ref_input.setPlaceholderText("Ej. 5678")
        layout.addWidget(self.ref_label)
        layout.addWidget(self.ref_input)
        self.metodo.currentTextChanged.connect(lambda m: self.ref_label.setVisible(m in ("Yape", "Plin")))
        self.ref_input.setVisible(False)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Cobrar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_data(self):
        m = self.metodo.currentText()
        r = self.ref_input.text().strip() if m in ("Yape", "Plin") else None
        return m, r


# VENTANA PRINCIPAL – SOLO INICIAR Y COBRAR

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("  Control de Duchas • Final ")
        self.resize(1100, 650)
        self.init_ui()
        self.timer = QTimer()
        self.timer.timeout.connect(self.actualizar_todo)
        self.timer.start(2000)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(35, 25, 35, 25)
        main_layout.setSpacing(35)

        # --- Panel de cabinas ---
        left_panel = QFrame()
        left_panel.setStyleSheet("background-color: #1a1a22; border-radius: 20px; padding: 22px;")
        left_layout = QVBoxLayout(left_panel)
        left_layout.addWidget(QLabel(" CABINAS", alignment=Qt.AlignCenter, 
                                    styleSheet="font-size: 17pt; font-weight: bold; color: #4fc3f7;"))

        grid = QGridLayout()
        grid.setSpacing(25)

        cabinas = get_cabinas()
        if not cabinas:
            QMessageBox.critical(self, "Error", "No hay cabinas registradas.")
            sys.exit(1)

        self.tarjetas = {}
        for i, (cid, nombre) in enumerate(cabinas):
            card = self.crear_tarjeta_cabina(nombre, cid)
            self.tarjetas[cid] = card
            grid.addWidget(card, i // 2, i % 2, Qt.AlignCenter)

        left_layout.addLayout(grid)
        main_layout.addWidget(left_panel, 1)

        # --- Panel de reporte ---
        right_panel = QFrame()
        right_panel.setStyleSheet("background-color: #1a1a22; border-radius: 20px; padding: 22px;")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(20)

        title = QLabel(" REPORTE DEL DÍA")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 17pt; font-weight: bold; color: #4fc3f7;")
        right_layout.addWidget(title)

        self.total_label = QLabel(" Total: S/. 0.00")
        self.total_label.setAlignment(Qt.AlignCenter)
        self.total_label.setStyleSheet("font-size: 14pt; font-weight: bold; color: #64ffda; background: #22222a; padding: 12px; border-radius: 10px;")
        right_layout.addWidget(self.total_label)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Cabina", "Usuario", "Inicio", "Fin", "Min", "Monto", "Método", "Ref"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setStyleSheet("""
            QTableWidget { background: #16161d; gridline-color: #333; color: #e0e0e0; alternate-background-color: #1e1e26; }
            QHeaderView::section { background: #0288d1; color: white; padding: 7px; font-weight: bold; }
        """)
        right_layout.addWidget(self.table)

        main_layout.addWidget(right_panel, 1)
        self.actualizar_todo()

    def crear_tarjeta_cabina(self, nombre, cid):
        card = QFrame()
        card.setFixedSize(320, 160)
        card.setStyleSheet("background: #22222a; border-radius: 16px; border: 1px solid #363640;")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        label = QLabel(nombre)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 15pt; font-weight: bold; color: #e0e0ff;")

        estado = QLabel()
        estado.setAlignment(Qt.AlignCenter)
        estado.setStyleSheet("font-size: 10pt; color: #4fc3f7; font-weight: bold;")

        btn_layout = QHBoxLayout()
        btn_start = QPushButton(" Iniciar")
        btn_cobrar = QPushButton(" Cobrar")
        btn_start.setFixedHeight(34)
        btn_cobrar.setFixedHeight(34)
        btn_start.setStyleSheet("background: #43a047; color: white; border-radius: 7px; font-weight: bold;")
        btn_cobrar.setStyleSheet("background: #0288d1; color: white; border-radius: 7px; font-weight: bold;")

        btn_start.clicked.connect(lambda _, c=cid: self.iniciar(c))
        btn_cobrar.clicked.connect(lambda _, c=cid: self.cobrar(c))

        btn_layout.addWidget(btn_start)
        btn_layout.addWidget(btn_cobrar)

        layout.addWidget(label)
        layout.addWidget(estado)
        layout.addStretch()
        layout.addLayout(btn_layout)

        #  Guardar referencias directas (SOLUCIÓN)
        card.estado_label = estado
        card.btn_start = btn_start
        card.btn_cobrar = btn_cobrar

        self.actualizar_estado_cabina(card, cid)
        return card

    def actualizar_estado_cabina(self, card, cid):
        activa = ducha_activa(cid)
        if activa:
            id_hist, inicio = activa
            ahora = datetime.now()
            minutos = max(1, int((ahora - inicio).total_seconds() // 60))
            monto = round(minutos * TARIFA, 2)
            card.estado_label.setText(f" EN USO · S/. {monto:.2f}")
            card.estado_label.setStyleSheet("color: #ffcc00; font-weight: bold;")
            card.btn_start.setEnabled(False)
            card.btn_cobrar.setEnabled(True)
        else:
            card.estado_label.setText(" DISPONIBLE")
            card.estado_label.setStyleSheet("color: #4caf50; font-weight: bold;")
            card.btn_start.setEnabled(True)
            card.btn_cobrar.setEnabled(False)

    def iniciar(self, cid):
        try:
            if ducha_activa(cid):
                QMessageBox.warning(self, " Advertencia", "Esta cabina ya está en uso.")
                return
            dlg = IniciarDuchaDialog(self)
            if dlg.exec_() == QDialog.Accepted:
                nombre, minutos = dlg.get_data()
                if iniciar_ducha(cid, nombre, minutos):
                    self.actualizar_estado_cabina(self.tarjetas[cid], cid)
                    QMessageBox.information(self, " Éxito", f"Usuario: {nombre}\nMinutos: {minutos}\nMonto: S/. {minutos * TARIFA:.2f}")
        except Exception as e:
            QMessageBox.critical(self, " Error", f"No se pudo iniciar:\n{str(e)}")

    def cobrar(self, cid):
        try:
            if not ducha_activa(cid):
                QMessageBox.warning(self, " Advertencia", "No hay ducha activa en esta cabina.")
                return

            id_hist, inicio = ducha_activa(cid)
            ahora = datetime.now()
            minutos = max(1, int((ahora - inicio).total_seconds() // 60))
            monto = round(minutos * TARIFA, 2)

            dlg = CobrarDialog(monto, self)
            if dlg.exec_() == QDialog.Accepted:
                metodo, ref = dlg.get_data()
                if finalizar_ducha(cid, metodo, ref):
                    self.actualizar_estado_cabina(self.tarjetas[cid], cid)
                    self.actualizar_todo()
                    QMessageBox.information(self, " Pago Registrado", f"Método: {metodo}\nMonto: S/. {monto:.2f}")
        except Exception as e:
            QMessageBox.critical(self, " Error", f"No se pudo cobrar:\n{str(e)}")

    def actualizar_todo(self):
        self.table.setRowCount(0)
        for row in get_reporte_hoy():
            r = self.table.rowCount()
            self.table.insertRow(r)
            inicio = row[2].strftime("%H:%M") if row[2] else ""
            fin = row[3].strftime("%H:%M") if row[3] else ""
            self.table.setItem(r, 0, QTableWidgetItem(row[0]))
            self.table.setItem(r, 1, QTableWidgetItem(row[1]))
            self.table.setItem(r, 2, QTableWidgetItem(inicio))
            self.table.setItem(r, 3, QTableWidgetItem(fin))
            self.table.setItem(r, 4, QTableWidgetItem(str(row[4])))
            self.table.setItem(r, 5, QTableWidgetItem(f"S/. {row[5]:.2f}"))
            self.table.setItem(r, 6, QTableWidgetItem(row[6]))
            self.table.setItem(r, 7, QTableWidgetItem(row[7] or ""))

        total = get_total_hoy()
        self.total_label.setText(f" Total: <b>S/. {total:.2f}</b>")

        for cid, card in self.tarjetas.items():
            self.actualizar_estado_cabina(card, cid)

# ESTILO VISUAL

def apply_style(app):
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet("""
        QMainWindow { background-color: #0d0d12; }
        QDialog, QMessageBox { background-color: #1a1a22; color: #e0e0e0; }
        QLineEdit, QComboBox, QSpinBox {
            background: #22222a; color: #e0e0e0; border: 1px solid #444; padding: 7px; border-radius: 6px;
        }
    """)


# EJECUCIÓN

if __name__ == "__main__":
    try:
        init_mysql_db()
    except Exception as e:
        QMessageBox.critical(None, " Error de BD", f"No se pudo conectar:\n{str(e)}")
        sys.exit(1)

    app = QApplication(sys.argv)
    apply_style(app)
    window = MainWindow()
    window.show() 
    sys.exit(app.exec_())