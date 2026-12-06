import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QLineEdit, QDoubleSpinBox, QComboBox, QDateEdit, QMessageBox,
    QDialog, QFormLayout, QHeaderView, QGroupBox)
from PyQt6.QtCore import Qt, QDate
from database import init_db, get_connection
from transport import Transport, add_transport, edit_transport, delete_transport, find_suitable_transport
from routing import get_all_locations, find_shortest_route
from orders import create_and_process_order, complete_order, get_all_orders
from reports import get_fleet_utilization_report, get_mileage_report, get_fuel_costs_report
import sqlite3


ADMIN_LOGIN = "admin"
ADMIN_PASSWORD = "123"


class AdminLoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход администратора")
        self.setFixedSize(300, 150)

        layout = QFormLayout(self)
        self.login_input = QLineEdit()
        self.login_input.setPlaceholderText("admin")
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pass_input.setPlaceholderText("123")

        layout.addRow("Логин:", self.login_input)
        layout.addRow("Пароль:", self.pass_input)

        btn_login = QPushButton("Войти")
        btn_login.clicked.connect(self.check_credentials)
        layout.addRow(btn_login)

    def check_credentials(self):
        if self.login_input.text().strip(
        ) == ADMIN_LOGIN and self.pass_input.text() == ADMIN_PASSWORD:
            self.accept()
        else:
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль!")


class VehicleDialog(QDialog):
    def __init__(self, parent=None, transport: Transport | None = None):
        super().__init__(parent)
        self.setWindowTitle("Редактировать ТС" if transport else "Добавить ТС")
        self.setFixedSize(320, 200)

        layout = QFormLayout(self)
        self.plate_input = QLineEdit(
            transport.plate_number if transport else "")
        self.model_input = QLineEdit(transport.model if transport else "")

        self.cap_input = QDoubleSpinBox()
        self.cap_input.setRange(0.1, 100.0)
        self.cap_input.setSuffix(" т")
        self.cap_input.setValue(transport.capacity if transport else 5.0)

        self.fuel_input = QDoubleSpinBox()
        self.fuel_input.setRange(1.0, 100.0)
        self.fuel_input.setSuffix(" л/100км")
        self.fuel_input.setValue(
            transport.base_fuel_rate if transport else 18.0)

        if transport:
            self.plate_input.setEnabled(False)

        layout.addRow("Госномер:", self.plate_input)
        layout.addRow("Марка и модель:", self.model_input)
        layout.addRow("Грузоподъёмность:", self.cap_input)
        layout.addRow("Базовый расход:", self.fuel_input)

        btn_save = QPushButton("Сохранить")
        btn_save.clicked.connect(self.accept)
        layout.addRow(btn_save)


class LogisticsApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Информационная система управления автопарком")
        self.resize(1050, 680)
        self.role = "client"

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        top_bar = QHBoxLayout()
        self.role_label = QLabel("Текущий режим: Клиент / Диспетчер")
        self.role_label.setStyleSheet("font-weight: bold; color: #333;")

        self.admin_btn = QPushButton("Вход для администратора")
        self.admin_btn.clicked.connect(self.toggle_admin_mode)

        top_bar.addWidget(self.role_label)
        top_bar.addStretch()
        top_bar.addWidget(self.admin_btn)
        main_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self.setup_orders_tab()
        self.setup_vehicles_tab()
        self.setup_routing_tab()
        self.setup_waybills_tab()
        self.setup_reports_tab()

        self.update_admin_ui()
        self.refresh_all_data()

    def toggle_admin_mode(self):
        if self.role == "client":
            dlg = AdminLoginDialog(self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.role = "admin"
                self.role_label.setText("Текущий режим: АДМИНИСТРАТОР")
                self.role_label.setStyleSheet(
                    "font-weight: bold; color: #b71c1c;")
                self.admin_btn.setText("Выйти из режима админа")
                self.update_admin_ui()
                QMessageBox.information(
                    self, "Успех", "Права администратора активированы.")
        else:
            self.role = "client"
            self.role_label.setText("Текущий режим: Клиент / Диспетчер")
            self.role_label.setStyleSheet("font-weight: bold; color: #333;")
            self.admin_btn.setText("Вход для администратора")
            self.update_admin_ui()

    def update_admin_ui(self):
        is_admin = (self.role == "admin")
        self.btn_add_ts.setEnabled(is_admin)
        self.btn_edit_ts.setEnabled(is_admin)
        self.btn_del_ts.setEnabled(is_admin)
        self.btn_complete_order.setEnabled(is_admin)

    def setup_orders_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        form_group = QGroupBox(
            "Оформление новой заявки (автоподбор ТС, расчёт маршрута и топлива)")
        form_layout = QHBoxLayout(form_group)

        self.combo_origin = QComboBox()
        self.combo_dest = QComboBox()
        self.cargo_name_input = QLineEdit()
        self.cargo_name_input.setPlaceholderText("Наименование груза")

        self.cargo_weight_input = QDoubleSpinBox()
        self.cargo_weight_input.setRange(0.1, 100.0)
        self.cargo_weight_input.setSuffix(" т")
        self.cargo_weight_input.setValue(2.0)

        self.delivery_date_input = QDateEdit(QDate.currentDate())
        self.delivery_date_input.setCalendarPopup(True)
        self.delivery_date_input.setDisplayFormat("yyyy-MM-dd")

        btn_create_order = QPushButton("Оформить заявку")
        btn_create_order.clicked.connect(self.handle_create_order)

        form_layout.addWidget(QLabel("Откуда:"))
        form_layout.addWidget(self.combo_origin)
        form_layout.addWidget(QLabel("Куда:"))
        form_layout.addWidget(self.combo_dest)
        form_layout.addWidget(self.cargo_name_input)
        form_layout.addWidget(QLabel("Вес:"))
        form_layout.addWidget(self.cargo_weight_input)
        form_layout.addWidget(QLabel("Дата:"))
        form_layout.addWidget(self.delivery_date_input)
        form_layout.addWidget(btn_create_order)

        layout.addWidget(form_group)

        self.orders_table = QTableWidget(0, 9)
        self.orders_table.setHorizontalHeaderLabels([
            "ID", "Откуда", "Куда", "Груз", "Вес (т)", "Дата", "Статус", "Автомобиль", "Дистанция (км)"
        ])
        self.orders_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.orders_table)

        self.btn_complete_order = QPushButton(
            "Завершить выбранный рейс (только админ)")
        self.btn_complete_order.clicked.connect(self.handle_complete_order)
        layout.addWidget(self.btn_complete_order)

        self.tabs.addTab(tab, "1. Заявки на перевозки")

    def handle_create_order(self):
        origin = self.combo_origin.currentText()
        dest = self.combo_dest.currentText()
        cargo = self.cargo_name_input.text().strip()
        weight = self.cargo_weight_input.value()
        date_str = self.delivery_date_input.date().toString("yyyy-MM-dd")

        if not cargo:
            QMessageBox.warning(self, "Ошибка", "Введите наименование груза.")
            return

        try:
            summary = create_and_process_order(
                origin, dest, cargo, weight, date_str)
            self.cargo_name_input.clear()
            self.refresh_all_data()
            QMessageBox.information(
                self,
                "Заявка оформлена",
                f"Заявка №{summary.order_id} принята в работу!\n"
                f"Назначена машина: {
                    summary.vehicle.model} ({
                    summary.vehicle.plate_number})\n"
                f"Маршрут: {
                    summary.route.path_description} ({
                    summary.route.total_distance} км)\n"
                f"Путевой лист №{
                    summary.waybill_id} | Топливо: {
                    summary.fuel_consumed} л"
            )
        except ValueError as e:
            QMessageBox.warning(self, "Невозможно оформить", str(e))

        except sqlite3.Error as e:
            QMessageBox.critical(
                self,
                "Ошибка базы данных",
                f"Не удалось сохранить заявку: {e}"
            )

    def handle_complete_order(self):
        row = self.orders_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Внимание", "Выберите заявку в таблице.")
            return
        order_id = int(self.orders_table.item(row, 0).text())
        if complete_order(order_id):
            self.refresh_all_data()
            QMessageBox.information(
                self, "Готово", f"Рейс по заявке №{order_id} завершён, машина свободна.")

    def setup_vehicles_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        search_bar = QHBoxLayout()
        self.search_weight_input = QDoubleSpinBox()
        self.search_weight_input.setRange(0.1, 100.0)
        self.search_weight_input.setSuffix(" т")
        btn_find = QPushButton("Подобрать свободное ТС под вес")
        btn_find.clicked.connect(self.handle_find_vehicle)

        search_bar.addWidget(QLabel("Проверка доступности ТС под вес груза:"))
        search_bar.addWidget(self.search_weight_input)
        search_bar.addWidget(btn_find)
        search_bar.addStretch()
        layout.addLayout(search_bar)
        self.vehicles_table = QTableWidget(0, 6)
        self.vehicles_table.setHorizontalHeaderLabels([
            "ID", "Госномер", "Марка и модель", "Грузоподъёмность (т)", "Расход (л/100км)", "Статус"])
        self.vehicles_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.vehicles_table)

        admin_btns = QHBoxLayout()
        self.btn_add_ts = QPushButton("Добавить ТС")
        self.btn_edit_ts = QPushButton("Редактировать ТС")
        self.btn_del_ts = QPushButton("Удалить ТС")
        self.btn_add_ts.clicked.connect(self.handle_add_vehicle)
        self.btn_edit_ts.clicked.connect(self.handle_edit_vehicle)
        self.btn_del_ts.clicked.connect(self.handle_delete_vehicle)
        admin_btns.addWidget(self.btn_add_ts)
        admin_btns.addWidget(self.btn_edit_ts)
        admin_btns.addWidget(self.btn_del_ts)
        layout.addLayout(admin_btns)
        self.tabs.addTab(tab, "2. Транспортные средства")

    def handle_find_vehicle(self):
        weight = self.search_weight_input.value()
        ts = find_suitable_transport(weight)
        if ts:
            QMessageBox.information(
                self, "Подходящее ТС найдено", ts.get_info())
        else:
            QMessageBox.warning(
                self,
                "Нет машин",
                f"Свободных машин от {weight} т сейчас нет.")

    def handle_add_vehicle(self):
        dlg = VehicleDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            ok = add_transport(
                dlg.plate_input.text(),
                dlg.model_input.text(),
                dlg.cap_input.value(),
                dlg.fuel_input.value(),
                role=self.role)
        if ok:
            self.refresh_all_data()
        else:
            QMessageBox.warning(
                self, "Ошибка", "ТС с таким госномером уже существует.")

    def handle_edit_vehicle(self):
        row = self.vehicles_table.currentRow()
        if row < 0:
            return
        ts = Transport(
            id=int(self.vehicles_table.item(row, 0).text()),
            plate_number=self.vehicles_table.item(row, 1).text(),
            model=self.vehicles_table.item(row, 2).text(),
            capacity=float(self.vehicles_table.item(row, 3).text()),
            base_fuel_rate=float(self.vehicles_table.item(row, 4).text()),
            status=self.vehicles_table.item(row, 5).text(),)
        dlg = VehicleDialog(self, ts)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            edit_transport(
                ts.id,
                dlg.model_input.text(),
                dlg.cap_input.value(),
                dlg.fuel_input.value(),
                role=self.role)
        self.refresh_all_data()

    def handle_delete_vehicle(self):
        row = self.vehicles_table.currentRow()
        if row < 0:
            return
        ts_id = int(self.vehicles_table.item(row, 0).text())
        try:
            delete_transport(ts_id, role=self.role)
            self.refresh_all_data()
        except Exception:
            QMessageBox.warning(
                self,
                "Ошибка",
                "Нельзя удалить ТС, по которому уже есть путевые листы.")

    def setup_routing_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        bar = QHBoxLayout()
        self.route_from = QComboBox()
        self.route_to = QComboBox()
        btn_calc = QPushButton("Найти кратчайший маршрут")
        btn_calc.clicked.connect(self.handle_test_route)
        bar.addWidget(QLabel("Пункт отправления:"))
        bar.addWidget(self.route_from)
        bar.addWidget(QLabel("Пункт назначения:"))
        bar.addWidget(self.route_to)
        bar.addWidget(btn_calc)
        layout.addLayout(bar)
        self.route_result_label = QLabel(
            "Выберите города и нажмите кнопку расчёта.")
        self.route_result_label.setStyleSheet(
            "font-size: 14px; padding: 15px; background: #f5f5f5;")
        layout.addWidget(self.route_result_label)
        layout.addStretch()
        self.tabs.addTab(tab, "3. Маршрутизация")

    def handle_test_route(self):
        res = find_shortest_route(
            self.route_from.currentText(),
            self.route_to.currentText())
        if res:
            self.route_result_label.setText(
                f"Оптимальный маршрут: {res.path_description}\n"
                f"Общая протяжённость: {res.total_distance} км"
            )
        else:
            self.route_result_label.setText(
                "Маршрут между выбранными пунктами не найден.")

    def setup_waybills_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.waybills_table = QTableWidget(0, 7)
        self.waybills_table.setHorizontalHeaderLabels([
            "№ ПЛ", "Дата создания", "Автомобиль", "Маршрут", "Пробег (км)", "Коэф. сезона", "Топливо (л)"])
        self.waybills_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.waybills_table)
        self.tabs.addTab(tab, "4. Путевые листы и топливо")

    def setup_reports_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        controls = QHBoxLayout()
        self.rep_type = QComboBox()
        self.rep_type.addItems([
            "1. Загрузка автопарка",
            "2. Пробеги транспортных средств",
            "3. Затраты на топливо"])
        self.rep_start = QDateEdit(QDate.currentDate().addMonths(-1))
        self.rep_start.setCalendarPopup(True)
        self.rep_start.setDisplayFormat("yyyy-MM-dd")
        self.rep_end = QDateEdit(QDate.currentDate())
        self.rep_end.setCalendarPopup(True)
        self.rep_end.setDisplayFormat("yyyy-MM-dd")
        self.fuel_price_input = QDoubleSpinBox()
        self.fuel_price_input.setRange(10.0, 200.0)
        self.fuel_price_input.setValue(65.0)
        self.fuel_price_input.setSuffix(" руб/л")
        btn_run_rep = QPushButton("Сформировать отчёт")
        btn_run_rep.clicked.connect(self.handle_generate_report)
        controls.addWidget(self.rep_type)
        controls.addWidget(QLabel("С:"))
        controls.addWidget(self.rep_start)
        controls.addWidget(QLabel("По:"))
        controls.addWidget(self.rep_end)
        controls.addWidget(QLabel("Цена топлива:"))
        controls.addWidget(self.fuel_price_input)
        controls.addWidget(btn_run_rep)
        layout.addLayout(controls)
        self.report_summary_label = QLabel("")
        self.report_summary_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.report_summary_label)
        self.report_table = QTableWidget()
        self.report_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.report_table)
        self.tabs.addTab(tab, "5. Отчётность")

    def handle_generate_report(self):
        d1 = self.rep_start.date().toString("yyyy-MM-dd")
        d2 = self.rep_end.date().toString("yyyy-MM-dd")
        idx = self.rep_type.currentIndex()
        if idx == 0:
            data = get_fleet_utilization_report(d1, d2)
            self.report_summary_label.setText(
                f"Всего ТС: {data['total_vehicles']} | В рейсе сейчас: {data['utilization_percent']}% | Статусы: {data['status_counts']}")
            rows = data["vehicles_detail"]
            self.fill_report_table(["Госномер", "Модель", "Текущий статус", "Рейсов за период"], [
                [r["plate_number"], r["model"], r["current_status"], str(r["trips_count"])] for r in rows])
        elif idx == 1:
            rows = get_mileage_report(d1, d2)
            self.report_summary_label.setText(
                "Отчёт по суммарным пробегам за выбранный период:")
            self.fill_report_table(["Госномер", "Модель", "Выполнено рейсов", "Общий пробег (км)"], [
                [r["plate_number"], r["model"], str(r["trips_count"]), str(r["total_mileage_km"])] for r in rows])
        elif idx == 2:
            price = self.fuel_price_input.value()
            rows = get_fuel_costs_report(d1, d2, fuel_price_per_liter=price)
            total_rub = round(sum(r["total_cost_rub"] for r in rows), 2)
            self.report_summary_label.setText(
                f"Итоговые затраты на топливо за период: {total_rub} руб.")
            self.fill_report_table(["Госномер", "Модель", "Пробег (км)", "Топливо (л)", "Затраты (руб.)"], [
                [r["plate_number"], r["model"], str(r["total_km"]), str(r["total_liters"]), str(r["total_cost_rub"])] for r in rows])

    def fill_report_table(self, headers: list[str], rows: list[list[str]]):
        self.report_table.clear()
        self.report_table.setColumnCount(len(headers))
        self.report_table.setHorizontalHeaderLabels(headers)
        self.report_table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                self.report_table.setItem(r_idx, c_idx, QTableWidgetItem(val))

    def refresh_all_data(self):
        cities = list(get_all_locations().values())
        for combo in (self.combo_origin, self.combo_dest,
                      self.route_from, self.route_to):
            curr = combo.currentText()
            combo.clear()
            combo.addItems(cities)
            if curr in cities:
                combo.setCurrentText(curr)

            with get_connection() as conn:
                v_rows = conn.execute(
                    "SELECT id, plate_number, model, capacity, base_fuel_rate, status FROM vehicles").fetchall()
                self.vehicles_table.setRowCount(len(v_rows))
                for r_idx, row in enumerate(v_rows):
                    for c_idx, val in enumerate(row):
                        self.vehicles_table.setItem(
                            r_idx, c_idx, QTableWidgetItem(str(val)))

        orders = get_all_orders()
        self.orders_table.setRowCount(len(orders))
        for r_idx, o in enumerate(orders):
            vals = [
                o["id"], o["origin"], o["dest"], o["cargo_name"],
                o["cargo_weight"], o["delivery_date"], o["status"],
                o["plate_number"], o["distance_km"]]
            for c_idx, val in enumerate(vals):
                self.orders_table.setItem(
                    r_idx, c_idx, QTableWidgetItem(str(val)))
        with get_connection() as conn:
            w_rows = conn.execute("""SELECT w.id, w.created_at, v.plate_number, cr.path_description,
            cr.total_distance, w.season_coeff, w.fuel_consumed
            FROM waybills w
            JOIN vehicles v ON w.vehicle_id = v.id
            JOIN calculated_routes cr ON w.route_id = cr.id
            ORDER BY w.id DESC""").fetchall()
            self.waybills_table.setRowCount(len(w_rows))
            for r_idx, row in enumerate(w_rows):
                for c_idx, val in enumerate(row):
                    self.waybills_table.setItem(
                        r_idx, c_idx, QTableWidgetItem(str(val)))


if __name__ == "__main__":
    init_db()
    app = QApplication(sys.argv)
    window = LogisticsApp()
    window.show()
    sys.exit(app.exec())