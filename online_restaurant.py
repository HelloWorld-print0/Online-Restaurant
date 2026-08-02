import secrets

from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, session as flask_session, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFError, CSRFProtect

from online_restaurant_db import Base, engine, Session, Users, Menu, Orders, Reservation

import os
import uuid

from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

FILES_PATH = 'static/menu'
TABLE_NUM = {
    '1-2': 5,
    '3-5': 3,
    '6-8': 2,
}

app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['MAX_FORM_MEMORY_SIZE'] = 1024 * 1024
app.config['MAX_FORM_PARTS'] = 500

app.config['SESSION_COOKIE_SAMESITE'] = 'Strict'

csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

Base.metadata.create_all(engine)


def get_reservation_page_data(cursor):
    now = datetime.now()
    available_tables = {}
    for table_type, total_count in TABLE_NUM.items():
        reserved_count = cursor.query(Reservation).filter(
            Reservation.type_table == table_type,
            Reservation.time_start >= now,
        ).count()
        available_tables[table_type] = max(total_count - reserved_count, 0)

    if current_user.nickname == 'Admin':
        reservations = cursor.query(Reservation).filter(
            Reservation.time_start >= now,
        ).order_by(Reservation.time_start).all()
    else:
        reservations = cursor.query(Reservation).filter(
            Reservation.user_id == current_user.id,
            Reservation.time_start >= now,
        ).order_by(Reservation.time_start).all()

    reservation_items = []
    for reservation in reservations:
        user = cursor.query(Users).filter_by(id=reservation.user_id).first()
        reservation_items.append({
            'id': reservation.id,
            'table_type': reservation.type_table,
            'time_start': reservation.time_start,
            'user_nickname': user.nickname if user else 'Unknown',
            'user_id': reservation.user_id,
        })

    return available_tables, reservation_items


@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    return "Запит заблоковано: неправильний або відсутній CSRF-токен", 403

@login_manager.user_loader
def load_user(user_id):
    with Session() as session:
        user = session.query(Users).filter_by(id=user_id).first()
        if user:
            return user

@app.after_request
def apply_csp(response):
    nonce = secrets.token_urlsafe(16)
    csp = (
        f"default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        f"style-src 'self' https://cdn.jsdelivr.net; "
        f"frame-ancestors 'none'; "
        f"base-uri 'self'; "
        f"form-action 'self'"
    )
    response.headers["Content-Security-Policy"] = csp
    response.set_cookie('nonce', nonce)
    return response

# --------------------------------------------------------------------------------------------

@app.route('/admin')
@login_required
def admin_navigation():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    return render_template('admin.html')

# --------------------------------------------------------------------------------------------

@app.route('/')
@app.route('/home')
def home():
    return render_template('home.html')

@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nickname = request.form['nickname']
        email = request.form['email']
        password = request.form['password']

        with Session() as cursor:
            if cursor.query(Users).filter_by(email=email).first() or cursor.query(Users).filter_by(nickname=nickname).first():
                flash('Користувач з таким email або нікнеймом вже існує!', 'danger')
                return render_template('register.html')

            new_user = Users(nickname=nickname, email=email)
            new_user.set_password(password)
            cursor.add(new_user)
            cursor.commit()
            cursor.refresh(new_user)
            login_user(new_user)
            return redirect(url_for('home'))
    return render_template('register.html')


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == 'POST':
        login_value = request.form['login']
        password = request.form['password']

        with Session() as cursor:
            user = cursor.query(Users).filter_by(nickname=login_value).first()
            if not user:
                user = cursor.query(Users).filter_by(email=login_value.lower()).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('home'))

            flash('Неправильний nickname/email або пароль!', 'danger')

    return render_template('login.html')


@app.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    if request.method == 'POST':
        logout_user()
        flash('Ви вийшли з акаунта')
        return redirect(url_for('login'))

    return render_template('logout.html')

# --------------------------------------------------------------------------------------------

@app.route('/menu')
def menu():
    with Session() as session:
        all_positions = session.query(Menu).filter_by(active = True).all()
    return render_template('menu.html',all_positions = all_positions)

@app.route('/check_menu', methods=['GET', 'POST'])
@login_required
def menu_check():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == 'POST':

        position_id = request.form['pos_id']
        with Session() as cursor:
            position_obj = cursor.query(Menu).filter_by(id=position_id).first()
            if 'change_status' in request.form:
                position_obj.active = not position_obj.active
            elif 'delete_position' in request.form:
                cursor.delete(position_obj)
            cursor.commit()

    with Session() as cursor:
        all_positions = cursor.query(Menu).all()
    return render_template('check_menu.html', all_positions=all_positions, current_admin_page='manage_menu')

# --------------------------------------------------------------------------------------------

@app.route("/add_position", methods=['GET', 'POST'])
@login_required
def add_position():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    if request.method == "POST":
        name = request.form['name']
        file = request.files.get('img')
        description = request.form['description']
        price = request.form['price']

        if not file or not file.filename:
            return 'Файл не выбран или загрузка не удалась'

        unique_filename = f"{uuid.uuid4()}_{file.filename}"
        output_path = os.path.join('static/menu', unique_filename)

        with open(output_path, 'wb') as f:
            f.write(file.read())

        with Session() as cursor:
            new_position = Menu(name=name, description=description,
                                price=price, file_name=unique_filename)
            cursor.add(new_position)
            cursor.commit()

        flash('Позиция добавлена успешно!')

    return render_template('add_position.html', current_admin_page='add_position')


@app.route('/position/<int:position_id>')
def position_detail(position_id):
    with Session() as session:
        position = session.query(Menu).filter_by(id=position_id, active=True).first()
        if not position:
            return redirect(url_for('menu'))
        return render_template('position.html', position=position)

# --------------------------------------------------------------------------------------------

@app.route('/orders')
@login_required
def orders():
    cart = flask_session.get('cart', {})
    cart_items = []
    total_price = 0

    with Session() as cursor:
        user_orders = cursor.query(Orders).filter_by(user_id=current_user.id).all()

        for position_id, quantity in cart.items():
            position = cursor.query(Menu).filter_by(id=int(position_id), active=True).first()
            if position:
                item_total = int(position.price) * int(quantity)
                total_price += item_total
                cart_items.append({
                    'position': position,
                    'quantity': quantity,
                    'total': item_total,
                })

    return render_template('orders.html', cart_items=cart_items, total_price=total_price, user_orders=user_orders)

# --------------------------------------------------------------------------------------------

@app.route('/add_to_cart/<int:position_id>', methods=['POST'])
@login_required
def add_to_cart(position_id):
    with Session() as cursor:
        position = cursor.query(Menu).filter_by(id=position_id, active=True).first()
        if not position:
            flash('Позиция не найдена')
            return redirect(url_for('menu'))

    cart = flask_session.get('cart', {})
    position_key = str(position_id)
    cart[position_key] = cart.get(position_key, 0) + 1
    flask_session['cart'] = cart
    flash('Позиция добавлена в корзину')
    return redirect(url_for('menu'))


@app.route('/remove_from_cart/<int:position_id>', methods=['POST'])
@login_required
def remove_from_cart(position_id):
    cart = flask_session.get('cart', {})
    cart.pop(str(position_id), None)
    flask_session['cart'] = cart
    return redirect(url_for('orders'))


@app.route('/clear_cart', methods=['POST'])
@login_required
def clear_cart():
    flask_session.pop('cart', None)
    return redirect(url_for('orders'))

# --------------------------------------------------------------------------------------------

@app.route('/create_order', methods=['POST'])
@login_required
def create_order():
    cart = flask_session.get('cart', {})
    if not cart:
        flash('Кошик порожній')
        return redirect(url_for('orders'))

    with Session() as cursor:
        order_items = []
        for position_id, quantity in cart.items():
            position = cursor.query(Menu).filter_by(id=int(position_id), active=True).first()
            if position:
                item_quantity = int(quantity)
                item_price = int(position.price)
                order_items.append({
                    'position_id': position.id,
                    'name': position.name,
                    'price': item_price,
                    'quantity': item_quantity,
                    'total': item_price * item_quantity,
                })

        if not order_items:
            flash('Кошик порожній')
            return redirect(url_for('orders'))

        order_list = {'items': order_items}
        new_order = Orders(order_list=order_list, order_time=datetime.now(), user_id=current_user.id)
        cursor.add(new_order)
        cursor.commit()
        cursor.refresh(new_order)

        flask_session.pop('cart', None)
        return redirect(url_for('order', id=new_order.id))


@app.route("/order/<int:id>")
@login_required
def order(id):
    with Session() as cursor:
        order = cursor.query(Orders).filter_by(id=id).first()
        if not order:
            flash('Замовлення не знайдено')
            return redirect(url_for('orders'))

        if current_user.nickname != 'Admin' and order.user_id != current_user.id:
            flash('Ви не можете переглядати це замовлення')
            return redirect(url_for('orders'))

        order_items = []
        total_price = 0

        if isinstance(order.order_list, dict) and 'items' in order.order_list:
            for item in order.order_list['items']:
                item_price = int(item.get('price', 0))
                item_quantity = int(item.get('quantity', 0))
                item_total = int(item.get('total', item_price * item_quantity))
                total_price += item_total
                order_items.append({
                    'name': item.get('name', 'Невідома позиція'),
                    'quantity': item_quantity,
                    'price': item_price,
                    'total': item_total,
                })
        else:
            for name, quantity in order.order_list.items():
                position = cursor.query(Menu).filter_by(name=name).first()
                item_quantity = int(quantity)
                if position:
                    item_price = int(position.price)
                    item_total = item_price * item_quantity
                    total_price += item_total
                else:
                    item_price = None
                    item_total = None

                order_items.append({
                    'name': name,
                    'quantity': item_quantity,
                    'price': item_price,
                    'total': item_total,
                })

    return render_template('order.html', order=order, order_items=order_items, total_price=total_price)

# --------------------------------------------------------------------------------------------

@app.route("/reserve_table", methods=['GET', 'POST'])
@login_required
def reserve_table():
    if request.method == 'POST':
        table_type = request.form['table_type']
        reserved_time_start = request.form['time']

        if table_type not in TABLE_NUM:
            flash('Оберіть правильний тип столика')
            return redirect(url_for('reserve_table'))

        try:
            reserved_time = datetime.strptime(reserved_time_start, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('Оберіть правильну дату та час')
            return redirect(url_for('reserve_table'))

        if reserved_time <= datetime.now():
            flash('Не можна бронювати столик на минулий час')
            return redirect(url_for('reserve_table'))

        with Session() as cursor:
            reserved_count = cursor.query(Reservation).filter_by(
                type_table=table_type,
                time_start=reserved_time,
            ).count()
            user_reserved_check = cursor.query(Reservation).filter_by(
                user_id=current_user.id,
                time_start=reserved_time,
            ).first()

            if user_reserved_check:
                message = 'У вас вже є бронь на цей час'
            elif reserved_count >= TABLE_NUM[table_type]:
                message = 'На жаль, на цей час усі столики цього типу вже зайняті'
            else:
                new_reserved = Reservation(
                    type_table=table_type,
                    time_start=reserved_time,
                    user_id=current_user.id,
                )
                cursor.add(new_reserved)
                cursor.commit()
                message = f'Бронь на {reserved_time.strftime("%d.%m.%Y %H:%M")} для {table_type} людей успішно створено!'
            return render_template('reserved.html', message=message)

    with Session() as cursor:
        available_tables, reservation_items = get_reservation_page_data(cursor)

    return render_template(
        'reserve_table.html',
        table_options=TABLE_NUM,
        available_tables=available_tables,
        reservations=reservation_items,
    )


@app.route('/cancel_reservation/<int:reservation_id>', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    with Session() as cursor:
        reservation = cursor.query(Reservation).filter_by(id=reservation_id).first()
        if not reservation:
            flash('Бронювання не знайдено')
            return redirect(url_for('reserve_table'))

        if current_user.nickname != 'Admin' and reservation.user_id != current_user.id:
            flash('Ви не можете видалити це бронювання')
            return redirect(url_for('reserve_table'))

        cursor.delete(reservation)
        cursor.commit()
        flash('Бронювання видалено')

    return redirect(url_for('reserve_table'))

# --------------------------------------------------------------------------------------------

@app.route('/all_users')
@login_required
def all_users():
    if current_user.nickname != 'Admin':
        return redirect(url_for('home'))

    with Session() as cursor:
        all_users = cursor.query(Users).with_entities(Users.id, Users.nickname, Users.email).all()
    return render_template('all_users.html', all_users=all_users, current_admin_page='all_users')

if __name__ == '__main__':
    app.run(debug=True)