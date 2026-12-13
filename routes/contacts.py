from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from extensions import db
from forms import ContactForm
from models import EmergencyContact, User

contacts_bp = Blueprint("contacts", __name__, url_prefix="/contacts")


@contacts_bp.get("/")
@login_required
def list_contacts():
    contacts = db.session.scalars(
        db.select(EmergencyContact)
        .where(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.priority, EmergencyContact.contact_name)
    ).all()
    return render_template("contacts.html", contacts=contacts, form=ContactForm(), editing=None)


@contacts_bp.post("/")
@login_required
def add_contact():
    form = ContactForm()
    if form.validate_on_submit():
        db.session.scalar(
            db.select(User.id)
            .where(User.id == current_user.id)
            .with_for_update()
        )
        count = db.session.scalar(
            db.select(db.func.count(EmergencyContact.id)).where(
                EmergencyContact.user_id == current_user.id
            )
        ) or 0
        if count >= 10:
            flash("You can register up to 10 emergency contacts.", "warning")
        else:
            contact = EmergencyContact(user_id=current_user.id)
            _apply_form(contact, form)
            db.session.add(contact)
            if _save_contact(form):
                flash("Emergency contact added.", "success")
                return redirect(url_for("contacts.list_contacts"))
    contacts = _get_contacts()
    return render_template("contacts.html", contacts=contacts, form=form, editing=None), 400


@contacts_bp.route("/<int:contact_id>/edit", methods=["GET", "POST"])
@login_required
def edit_contact(contact_id):
    contact = _owned_contact(contact_id)
    form = ContactForm(obj=contact)
    if form.validate_on_submit():
        _apply_form(contact, form)
        if _save_contact(form):
            flash("Emergency contact updated.", "success")
            return redirect(url_for("contacts.list_contacts"))
    return render_template(
        "contacts.html",
        contacts=_get_contacts(),
        form=form,
        editing=contact.id,
    ), 400 if form.is_submitted() and not form.validate() else 200


@contacts_bp.post("/<int:contact_id>/delete")
@login_required
def delete_contact(contact_id):
    contact = _owned_contact(contact_id)
    db.session.delete(contact)
    db.session.commit()
    flash("Emergency contact removed.", "success")
    return redirect(url_for("contacts.list_contacts"))


def _apply_form(contact, form):
    contact.contact_name = form.contact_name.data.strip()
    contact.relationship = form.relationship.data.strip()
    contact.phone = form.phone.data
    contact.email = form.email.data.strip().lower() if form.email.data else None
    contact.priority = form.priority.data


def _save_contact(form):
    try:
        db.session.commit()
        return True
    except IntegrityError:
        db.session.rollback()
        form.phone.errors.append("This phone number is already on your contact list.")
        return False


def _get_contacts():
    return db.session.scalars(
        db.select(EmergencyContact)
        .where(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.priority, EmergencyContact.contact_name)
    ).all()


def _owned_contact(contact_id):
    contact = db.session.get(EmergencyContact, contact_id)
    if contact is None or contact.user_id != current_user.id:
        abort(404)
    return contact
