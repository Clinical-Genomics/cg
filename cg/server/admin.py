"""Module for Flask-Admin views"""

from collections.abc import Callable
from gettext import gettext

from flask import flash, redirect, request, session, url_for
from flask_admin.actions import action
from flask_admin.contrib.sqla import ModelView
from flask_admin.contrib.sqla.tools import get_query_for_ids
from flask_dance.contrib.google import google
from markupsafe import Markup, escape
from sqlalchemy import inspect
from wtforms.form import Form

from cg.constants.constants import NG_UL_SUFFIX, CaseActions, DataDelivery, Workflow
from cg.models.orders.constants import OrderType
from cg.server.app_config import app_config
from cg.server.ext import applications_service, db, sample_service
from cg.server.utils import MultiCheckboxField
from cg.store.models import Application, LabPrepMethodVersion
from cg.utils.flask.enum import SelectEnumField
from cg.utils.number_formatter import Si


class BaseView(ModelView):
    """Base for the specific views. The export button exports the selected rows, if any are selected."""

    can_export = True
    # Flask-Admin's descriptor for this attribute is untyped, declare the type it actually has
    column_formatters: dict[str, Callable]
    # Adds the ids of the selected rows to the export button's URL
    list_template = "admin/model/export_selected_list.html"
    # Export raw values instead of the HTML links produced by column_formatters
    column_formatters_export = {}

    def get_query(self):
        query = super().get_query()
        if request.endpoint == f"{self.endpoint}.export":
            if selected_ids := request.args.getlist("selected_id"):
                query = get_query_for_ids(query, self.model, selected_ids)
        return query

    def get_export_value(self, model, name):
        """Export raw values, but use the formatter for columns that only exist through one."""
        formatter = self.column_formatters.get(name)
        if formatter and not hasattr(model, name):
            value = formatter(self, None, model, name)
            return Markup(value or "").striptags()
        return super().get_export_value(model, name)

    def is_accessible(self):
        user = db.get_user_by_email(email=session.get("user_email"))
        return bool(google.authorized and user and user.is_admin)

    def inaccessible_callback(self, name, **kwargs):
        # redirect to login page if user doesn't have access
        return redirect(url_for("google.login", next=request.url))


def view_hifi_yield_si_unit_formatted(unused1, unused2, model, unused3):
    del unused1, unused2, unused3

    if model.hifi_yield is None:
        return None

    formatted_number = Si.prefix(value=model.hifi_yield, unit="b")
    return Markup(formatted_number)


def view_reads_large_number_formatted(unused1, unused2, model, unused3):
    del unused1, unused2, unused3

    if model.reads is None:
        return None

    formatted_number = Si.group_digits(model.reads)
    return Markup(formatted_number)


def view_priority(unused1, unused2, model, unused3):
    """column formatter for priority"""
    del unused1, unused2, unused3
    return Markup("%s" % model.priority.name) if model else ""


def view_flow_cell_model(unused1, unused2, model, unused3):
    """column formatter for priority"""
    del unused1, unused2, unused3
    return Markup("%s" % model.device.model)


def view_smrt_cell_model(unused1, unused2, model, unused3):
    del unused1, unused2, unused3
    return Markup("%s" % model.device.model)


def view_case_sample_link(unused1, unused2, model, unused3):
    """column formatter to open the case-sample view"""

    del unused1, unused2, unused3

    return Markup(
        "<a href='%s'>%s</a>"
        % (url_for("casesample.index_view", search=f"={model.internal_id}"), model.internal_id)
    )


def view_illumina_sample_sequencing_metrics_link(unused1, unused2, model, unused3):
    """column formatter to open the case-sample view"""

    del unused1, unused2, unused3

    return Markup(
        "<a href='%s'>%s</a>"
        % (
            url_for(
                "illuminasamplesequencingmetrics.index_view", search=f"={model.device.internal_id}"
            ),
            model.device.internal_id,
        )
    )


def view_application_version_link(unused1, unused2, model, unused3):
    """column formatter to open the case-sample view"""

    del unused1, unused2, unused3

    url: str = url_for("applicationversion.index_view", search=model.tag)
    return Markup(f"<a href='{url}'>{model.tag}</a>")


def view_application_link_via_application_version(unused1, unused2, model, unused3):
    """column formatter to open this view"""
    del unused1, unused2, unused3
    return Markup(
        "<a href='%s'>%s</a>"
        % (
            url_for("application.index_view", search=model.application_version.application.tag),
            model.application_version,
        )
    )


def view_pacbio_sample_sequencing_metrics_link(unused1, unused2, model, unused3):
    """column formatter to open the case-sample view"""

    del unused1, unused2, unused3

    return Markup(
        "<a href='%s'>%s</a>"
        % (
            url_for(
                "pacbiosamplesequencingmetrics.index_view", search=f"={model.device.internal_id}"
            ),
            model.device.internal_id,
        )
    )


def view_cap_text_column_width(unused1, unused2, model, attribute_name):
    """Column formatter to cap long text columns to a readable width."""
    del unused1, unused2
    text = getattr(model, attribute_name)
    return (
        Markup(
            "<div style='max-width: 400px; white-space: normal; overflow-wrap: break-word;'>"
            f"{escape(text)}</div>"
        )
        if text
        else ""
    )


def view_sample_concentration_minimum(unused1, unused2, model, unused3):
    """Column formatter to append unit"""
    del unused1, unused2, unused3
    return (
        str(model.sample_concentration_minimum) + NG_UL_SUFFIX
        if model.sample_concentration_minimum
        else None
    )


def view_sample_concentration_maximum(unused1, unused2, model, unused3):
    """Column formatter to append unit"""
    del unused1, unused2, unused3
    return (
        str(model.sample_concentration_maximum) + NG_UL_SUFFIX
        if model.sample_concentration_maximum
        else None
    )


def view_sample_concentration_minimum_cfdna(unused1, unused2, model, unused3):
    """Column formatter to append unit"""
    del unused1, unused2, unused3
    return (
        str(model.sample_concentration_minimum_cfdna) + NG_UL_SUFFIX
        if model.sample_concentration_minimum_cfdna
        else None
    )


def view_sample_concentration_maximum_cfdna(unused1, unused2, model, unused3):
    """Column formatter to append unit"""
    del unused1, unused2, unused3
    return (
        str(model.sample_concentration_maximum_cfdna) + NG_UL_SUFFIX
        if model.sample_concentration_maximum_cfdna
        else None
    )


def view_user_link(unused1, unused2, model, property_name):
    """Column formatter used for linking to the User table."""
    del unused1, unused2
    contact_name: str = getattr(model, property_name)
    return (
        Markup(
            "<a href='%s'>%s</a>"
            % (url_for("user.index_view", search=f"{contact_name}"), contact_name)
        )
        if contact_name
        else ""
    )


def view_customer_link(unused1, unused2, model, unused3):
    """column formatter to open this view"""
    del unused1, unused2, unused3
    markup = ""
    if model.customer:
        markup += Markup(
            " <a href='%s'>%s</a>"
            % (
                url_for("customer.index_view", search=f"={model.customer.internal_id}"),
                model.customer,
            )
        )

    return markup


def view_ticket_link(unused1, unused2, model, attribute_name):
    """Column formatter used to add hyperlink to ticket ID, if applicable."""
    del unused1, unused2

    # Ticket attribute called differently from models, infer attribute name from args
    ticket_attr = getattr(model, attribute_name)
    ticket_str = str(ticket_attr).strip()

    # Freshdesk ticket IDs have >=7 digits
    return _get_ticket_markups(ticket_str)


def view_ticket_link_via_order(_view, _context, model, attribute):
    """
    Column formatter used to add hyperlink to the ticketing system, where the model has a
    relationship to the Order table.
    """
    order_attr, ticket_attr = attribute.split(".")
    order = getattr(model, order_attr)
    ticket_str = str(getattr(order, ticket_attr))
    return _get_ticket_markups(ticket_str)


def view_tickets_links(unused1, unused2, model, unused3):
    """Column formatter used to add hyperlinks to comma-separated ticket IDs, if applicable. Assumes attribute name 'tickets'."""
    del unused1, unused2, unused3

    tickets_list = str(model.tickets).strip().split(sep=",")

    tickets_markups = []
    for ticket in tickets_list:
        ticket_str = str(ticket).strip()

        # Freshdesk ticket IDs have >=7 digits
        tickets_markups.append(_get_ticket_markups(ticket_str))

    return Markup(", ".join(tickets_markups))


def _get_ticket_markups(ticket_str: str) -> str:
    # Freshdesk tickets are 7 digits
    if len(ticket_str) >= 7:
        ticket_link = f"{app_config.freshdesk_url}/a/tickets/{ticket_str}"
        ticket_markup = Markup(f"<a href='{ticket_link}'>{ticket_str}</a>")
        return ticket_markup
    else:
        return ticket_str


class ApplicationView(BaseView):
    """Admin view for Model.Application"""

    page_size = 100

    column_list = [column.name for column in inspect(Application).columns] + ["order_types"]

    column_editable_list = [
        "description",
        "is_accredited",
        "target_reads",
        "percent_reads_guaranteed",
        "target_hifi_yield",
        "percent_hifi_yield_guaranteed",
        "comment",
        "prep_category",
        "read_type",
        "sequencing_depth",
        "min_sequencing_depth",
        "is_external",
        "turnaround_time",
        "sample_concentration",
        "sample_concentration_minimum",
        "sample_concentration_maximum",
        "sample_concentration_minimum_cfdna",
        "sample_concentration_maximum_cfdna",
        "priority_processing",
        "is_archived",
        "lims_workflow_id",
    ]
    column_exclude_list = [
        "category",
        "created_at",
        "minimum_order",
        "percent_kth",
        "sample_amount",
        "sample_concentration",
        "sample_concentration_maximum",
        "sample_concentration_maximum_cfdna",
        "sample_concentration_minimum",
        "sample_concentration_minimum_cfdna",
        "sample_volume",
        "updated_at",
    ]
    column_formatters = {
        "tag": view_application_version_link,
        "sample_concentration_minimum": view_sample_concentration_minimum,
        "sample_concentration_maximum": view_sample_concentration_maximum,
        "sample_concentration_minimum_cfdna": view_sample_concentration_minimum_cfdna,
        "sample_concentration_maximum_cfdna": view_sample_concentration_maximum_cfdna,
    }
    column_filters = ["prep_category", "is_accredited", "is_archived", "read_type", "is_external"]
    column_searchable_list = ["tag", "prep_category", "description", "details"]
    form_excluded_columns = ["category", "versions", "order_type_applications"]
    form_extra_fields = {
        "suitable_order_types": MultiCheckboxField(
            "Order Types", choices=[(choice, choice.name) for choice in OrderType]
        )
    }

    @staticmethod
    def view_application_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for("application.index_view", search=model.application.tag),
                    model.application.tag,
                )
            )
            if model.application
            else ""
        )

    def on_model_change(self, form: Form, model: Application, is_created: bool):
        """Override to persist entries to the OrderTypeApplication table."""
        super(ApplicationView, self).on_model_change(form=form, model=model, is_created=is_created)
        if "suitable_order_types" in form.data:
            order_types: list[OrderType] = form["suitable_order_types"].data
            applications_service.update_application_order_types(
                application=model, order_types=order_types
            )

    def edit_form(self, obj=None):
        """Override to prefill the order types according to the current Application entry."""
        form = super(ApplicationView, self).edit_form(obj)

        # Pre-select the existing order types for the application
        if obj and request.method != "POST":
            form.suitable_order_types.data = obj.order_types
        return form


class ApplicationVersionView(BaseView):
    """Admin view for Model.ApplicationVersion"""

    column_default_sort = ("valid_from", True)
    column_editable_list = [
        "valid_from",
        "price_standard",
        "price_priority",
        "price_express",
        "price_clinical_trials",
        "price_research",
    ]
    column_list = (
        "application",
        "version",
        "valid_from",
        "price_standard",
        "price_priority",
        "price_express",
        "price_clinical_trials",
        "price_research",
        "comment",
    )
    column_exclude_list = ["created_at", "updated_at"]
    column_filters = ["application.is_archived", "application.tag", "version"]
    column_formatters = {"application": ApplicationView.view_application_link}
    column_searchable_list = ["application.tag"]
    edit_modal = True
    create_modal = True
    form_excluded_columns = ["samples", "pools", "microbial_samples"]


class ApplicationLimitationsView(BaseView):
    """Admin view for Model.ApplicationLimitations."""

    column_list = (
        "application",
        "workflow",
        "limitations",
        "comment",
        "created_at",
        "updated_at",
    )
    column_formatters = {
        "application": ApplicationView.view_application_link,
        "limitations": view_cap_text_column_width,
    }
    column_filters = ["application.tag", "workflow"]
    column_searchable_list = ["application.tag"]
    column_editable_list = ["comment"]
    form_excluded_columns = ["created_at", "updated_at"]
    form_extra_fields = {"workflow": SelectEnumField(enum_class=Workflow)}
    create_modal = True
    edit_modal = True


class BedView(BaseView):
    """Admin view for Model.Bed"""

    column_default_sort = "name"
    column_editable_list = ["comment"]
    column_exclude_list = ["created_at"]
    column_filters = []
    column_searchable_list = ["name"]
    form_excluded_columns = ["created_at", "updated_at"]

    @staticmethod
    def view_bed_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (url_for("bed.index_view", search=model.bed.name), model.bed.name)
            )
            if model.bed
            else ""
        )


class BedVersionView(BaseView):
    """Admin view for Model.BedVersion"""

    column_default_sort = ("updated_at", True)
    column_editable_list = ["shortname", "filename", "comment", "designer", "checksum"]
    column_exclude_list = ["created_at"]
    form_excluded_columns = ["created_at", "updated_at", "samples"]
    column_filters = []
    column_formatters = {"bed": BedView.view_bed_link}
    column_searchable_list = ["bed.name"]
    edit_modal = True


class LabPrepMethodView(BaseView):
    """Admin view for Model.LabPrepMethod"""

    column_default_sort = "name"
    column_filters = []
    column_searchable_list = ["name"]
    form_excluded_columns = ["versions"]

    @staticmethod
    def view_lab_prep_method_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for("labprepmethod.index_view", search=model.lab_prep_method.name),
                    model.lab_prep_method.name,
                )
            )
            if model.lab_prep_method
            else ""
        )


class LabPrepMethodVersionView(BaseView):
    """Admin view for Model.LabPrepMethodVersion"""

    column_default_sort = ("created_at", True)
    column_list = [
        "lab_prep_method",
        "major",
        "minor",
        "validation_link",
        "created_at",
        "created_by",
    ]
    column_editable_list = ["validation_link"]
    column_filters = []
    column_formatters = {
        "lab_prep_method": LabPrepMethodView.view_lab_prep_method_link,
        "created_by": view_user_link,
    }
    column_searchable_list = ["lab_prep_method.name"]
    form_excluded_columns = ["created_at", "created_by", "sample_links"]
    edit_modal = True

    def on_model_change(self, form: Form, model: LabPrepMethodVersion, is_created: bool):
        """Override to auto-fill created_by with the currently logged in user."""
        super().on_model_change(form=form, model=model, is_created=is_created)
        if is_created:
            model.created_by = db.get_user_by_email(email=session.get("user_email"))


class CustomerView(BaseView):
    """Admin view for Model.Customer"""

    column_editable_list = [
        "collaborations",
        "comment",
        "label",
        "loqus_upload",
        "priority",
        "return_samples",
        "scout_access",
    ]
    column_list = [
        "internal_id",
        "name",
        "label",
        "primary_contact",
        "delivery_contact",
        "lab_contact",
        "priority",
        "agreement_registration",
        "invoice_reference",
        "return_samples",
        "scout_access",
        "data_archive_location",
        "comment",
    ]
    column_filters = ["priority", "scout_access", "data_archive_location", "label"]
    column_formatters = {
        "delivery_contact": view_user_link,
        "lab_contact": view_user_link,
        "primary_contact": view_user_link,
    }
    column_searchable_list = ["internal_id", "label", "name", "primary_contact.name"]
    form_excluded_columns = ["families", "samples", "pools", "orders", "invoices"]


class CollaborationView(BaseView):
    """Admin view for Model.CustomerGroup"""

    column_editable_list = ["name"]
    column_filters = []
    column_hide_backrefs = False
    column_list = ("internal_id", "name", "customers")
    column_searchable_list = ["internal_id", "name"]


class CaseView(BaseView):
    """Admin view for Model.Case"""

    column_default_sort = ("created_at", True)
    column_editable_list = ["action", "comment"]
    column_list = [
        "internal_id",
        "name",
        "customer",
        "tickets",
        "action",
        "priority",
        "ordered_at",
        "aggregated_sequencing_qc",
        "data_analysis",
        "data_delivery",
        "_panels",
        "comment",
    ]
    column_exclude_list = ["created_at", "_cohorts", "synopsis"]
    column_filters = [
        "customer.internal_id",
        "priority",
        "action",
        "data_analysis",
        "data_delivery",
        "tickets",
    ]
    column_formatters = {
        "customer": view_customer_link,
        "internal_id": view_case_sample_link,
        "priority": view_priority,
        "tickets": view_tickets_links,
    }
    column_searchable_list = [
        "internal_id",
        "name",
        "customer.internal_id",
        "tickets",
    ]
    form_ajax_refs = {
        "orders": {
            "fields": ["id", "ticket_id"],
            "page_size": 20,
        }
    }
    form_excluded_columns = [
        "analyses",
        "_cohorts",
        "links",
        "synopsis",
    ]
    form_extra_fields = {
        "data_analysis": SelectEnumField(enum_class=Workflow),
        "data_delivery": SelectEnumField(enum_class=DataDelivery),
    }

    @staticmethod
    def view_case_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        markup = ""
        if model.case:
            markup += Markup(
                " <a href='%s'>%s</a>"
                % (url_for("case.index_view", search=f"={model.case.internal_id}"), model.case)
            )

        return markup

    @action(
        "set_hold",
        "Set action to hold",
        "Are you sure you want to set the action for selected families to hold?",
    )
    def action_set_hold(self, ids: list[str]):
        self.set_action_for_cases(action=CaseActions.HOLD, case_entry_ids=ids)

    @action(
        "set_empty",
        "Set action to Empty",
        "Are you sure you want to set the action for selected families to Empty?",
    )
    def action_set_empty(self, ids: list[str]):
        self.set_action_for_cases(action=None, case_entry_ids=ids)

    def set_action_for_cases(self, action: CaseActions | None, case_entry_ids: list[str]):
        try:
            for entry_id in case_entry_ids:
                case = db.get_case_by_entry_id(entry_id=entry_id)
                if case:
                    case.action = action

            db.session.commit()

            num_families = len(case_entry_ids)
            action_message = (
                f"Families were set to {action}."
                if num_families == 1
                else f"{num_families} families were set to {action}."
            )
            flash(action_message)

        except Exception as ex:
            if not self.handle_view_exception(ex):
                raise

            flash(gettext(f"Failed to set case action. {str(ex)}"))


class InvoiceView(BaseView):
    """Admin view for Model.Invoice"""

    column_default_sort = ("created_at", True)
    column_editable_list = ["comment"]
    column_list = (
        "id",
        "customer",
        "created_at",
        "updated_at",
        "invoiced_at",
        "comment",
        "discount",
        "price",
    )
    column_formatters = {"customer": view_customer_link}
    column_searchable_list = ["customer.internal_id", "customer.name", "id"]

    @staticmethod
    def view_invoice_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for("invoice.index_view", search=model.invoice.id),
                    (
                        model.invoice.invoiced_at.date()
                        if model.invoice.invoiced_at
                        else "In progress"
                    ),
                )
            )
            if model.invoice
            else ""
        )


class AnalysisView(BaseView):
    """Admin view for Model.Analysis"""

    column_default_sort = ("created_at", True)
    column_editable_list = ["is_primary", "comment"]
    column_filters = ["workflow", "workflow_version", "is_primary"]
    column_formatters = {"case": CaseView.view_case_link}
    column_searchable_list = [
        "case.internal_id",
        "case.name",
    ]
    form_ajax_refs = {
        "case": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        }
    }


class IlluminaFlowCellView(BaseView):
    """Admin view for Model.IlluminaSequencingRun"""

    column_list = (
        "internal_id",
        "model",
        "sequencer_type",
        "sequencer_name",
        "data_availability",
        "has_backup",
        "total_reads",
        "total_undetermined_reads",
        "percent_undetermined_reads",
        "percent_q30",
        "mean_quality_score",
        "total_yield",
        "yield_q30",
        "cycles",
        "demultiplexing_software",
        "demultiplexing_software_version",
        "sequencing_started_at",
        "sequencing_completed_at",
        "demultiplexing_started_at",
        "demultiplexing_completed_at",
        "archived_at",
    )
    column_formatters = {
        "internal_id": view_illumina_sample_sequencing_metrics_link,
        "model": view_flow_cell_model,
    }
    column_default_sort = ("sequencing_completed_at", True)
    column_filters = ["sequencer_type", "sequencer_name", "data_availability"]
    column_editable_list = ["data_availability"]
    column_searchable_list = ["sequencer_type", "sequencer_name", "device.internal_id"]
    column_sortable_list = [
        ("internal_id", "device.internal_id"),
        "sequencer_type",
        "sequencer_name",
        "data_availability",
        "has_backup",
        "sequencing_started_at",
        "sequencing_completed_at",
        "demultiplexing_started_at",
        "demultiplexing_completed_at",
        "archived_at",
    ]

    @staticmethod
    def view_flow_cell_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for(
                        "illuminasequencingrun.index_view",
                        search=model.instrument_run.device.internal_id,
                    ),
                    model.instrument_run.device.internal_id,
                )
            )
            if model.instrument_run.device
            else ""
        )


class OrganismView(BaseView):
    """Admin view for Model.Organism"""

    column_default_sort = ("created_at", True)
    column_editable_list = ["internal_id", "name", "reference_genome", "comment"]
    column_searchable_list = ["internal_id", "name", "reference_genome"]


class OrderView(BaseView):
    """Admin view for Model.Order"""

    column_default_sort = ("order_date", True)
    column_editable_list = ["is_open"]
    column_formatters = {
        "customer": view_customer_link,
        "ticket_id": view_ticket_link,
    }
    column_searchable_list = ["id", "ticket_id"]
    column_display_pk = True
    create_modal = True
    edit_modal = True
    form_ajax_refs = {
        "analyses": {
            "fields": ["case_internal_id"],
            "page_size": 20,
        },
        "cases": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        },
        "customer": {
            "fields": ["internal_id"],
            "page_size": 20,
        },
        "pools": {"fields": ["name"], "page_size": 20},
    }


class PanelView(BaseView):
    """Admin view for Model.Panel"""

    column_editable_list = ["current_version", "name"]
    column_filters = ["customer.internal_id"]
    column_formatters = {"customer": view_customer_link}
    column_searchable_list = ["customer.internal_id", "name", "abbrev"]
    create_modal = True
    edit_modal = True


class PoolView(BaseView):
    """Admin view for Model.Pool"""

    column_default_sort = ("created_at", True)
    column_filters = ["customer.internal_id", "application_version.application"]
    column_formatters = {
        "application_version": view_application_link_via_application_version,
        "customer": view_customer_link,
        "invoice": InvoiceView.view_invoice_link,
        "order.ticket_id": view_ticket_link_via_order,
    }
    column_list = [
        "application_version",
        "customer",
        "invoice",
        "comment",
        "created_at",
        "delivered_at",
        "name",
        "no_invoice",
        "order.name",
        "ordered_at",
        "received_at",
        "order.ticket_id",
    ]
    column_labels = {"order.ticket_id": "Ticket", "order.name": "Order"}
    column_searchable_list = ["name", "order.name", "order.ticket_id", "customer.internal_id"]

    form_ajax_refs = {
        "customer": {
            "fields": ["internal_id"],
            "page_size": 20,
        },
        "invoice": {"fields": ["invoiced_at"], "page_size": 20},
        "order": {"fields": ["id", "ticket_id"], "page_size": 20},
        "samples": {
            "fields": ["name", "internal_id"],
            "page_size": 20,
        },
    }


class SampleView(BaseView):
    """Admin view for Model.Sample."""

    column_list = [
        "internal_id",
        "name",
        "sex",
        "subject_id",
        "customer",
        "original_ticket",
        "comment",
        "is_cancelled",
        "priority",
        "application_version",
        "capture_kit",
        "is_tumour",
        "reads",
        "hifi_yield",
        "control",
        "organism",
        "reference_genome",
        "invoice",
        "no_invoice",
        "order",
        "lims_status",
        "from_sample",
        "downsampled_to",
        "loqusdb_id",
        "ordered_at",
        "received_at",
        "prepared_at",
        "last_sequenced_at",
        "delivered_at",
        "skip_compression",
    ]
    column_default_sort = ("created_at", True)
    column_editable_list = [
        "comment",
        "downsampled_to",
        "is_tumour",
        "last_sequenced_at",
        "lims_status",
        "sex",
        "skip_compression",
    ]
    column_filters = [
        "application_version.application",
        "capture_kit",
        "customer.internal_id",
        "lims_status",
        "priority",
        "sex",
        "skip_compression",
        "control",
    ]
    column_formatters = {
        "application_version": view_application_link_via_application_version,
        "customer": view_customer_link,
        "reads": view_reads_large_number_formatted,
        "hifi_yield": view_hifi_yield_si_unit_formatted,
        "internal_id": view_case_sample_link,
        "invoice": InvoiceView.view_invoice_link,
        "original_ticket": view_ticket_link,
        "priority": view_priority,
    }
    column_searchable_list = [
        "internal_id",
        "name",
        "subject_id",
        "customer.internal_id",
        "original_ticket",
    ]
    form_excluded_columns = [
        "age_at_sampling",
        "deliveries",
        "father_links",
        "flowcells",
        "invoice",
        "_phenotype_groups",
        "_phenotype_terms",
        "links",
        "mother_links",
        "sequencing_metrics",
    ]
    form_ajax_refs = {
        "application_version": {"fields": ["application_tag"], "page_size": 20},
        "customer": {
            "fields": ["internal_id"],
            "page_size": 20,
        },
        "organism": {"fields": ["internal_id", "name"], "page_size": 20},
        "pool": {"fields": ["name"], "page_size": 20},
    }

    @staticmethod
    def view_sample_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for("sample.index_view", search=f"={model.sample.internal_id}"),
                    model.sample,
                )
            )
            if model.sample
            else ""
        )

    @action(
        "cancel_samples",
        "Cancel samples",
        "Are you sure you want to cancel the selected samples?",
    )
    def cancel_samples(self, entry_ids: list[str]) -> None:
        user_email: str | None = session.get("user_email")
        message: str = sample_service.cancel_samples(
            sample_ids=entry_ids,
            user_email=user_email,
        )
        flash(message)


class CaseSampleView(BaseView):
    """Admin view for Model.caseSample"""

    column_default_sort = ("created_at", True)
    column_editable_list = ["should_deliver_sample", "status"]
    column_filters = ["should_deliver_sample", "status"]
    column_formatters = {
        "case": CaseView.view_case_link,
        "sample": SampleView.view_sample_link,
    }
    column_searchable_list = [
        "case.internal_id",
        "case.name",
        "sample.internal_id",
        "sample.name",
        "father.internal_id",
        "father.name",
        "mother.internal_id",
        "mother.name",
    ]
    create_modal = True
    edit_modal = True
    form_ajax_refs = {
        "case": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        },
        "sample": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        },
        "mother": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        },
        "father": {
            "fields": ["internal_id", "name"],
            "page_size": 20,
        },
    }


class UserView(BaseView):
    """Admin view for Model.User"""

    column_default_sort = "name"
    column_editable_list = ["order_portal_login"]
    column_filters = ["is_admin", "order_portal_login", "customers"]
    column_hide_backrefs = False
    column_list = ("name", "email", "is_admin", "order_portal_login", "customers")
    column_searchable_list = ["name", "email", "customers.name", "customers.internal_id"]
    create_modal = True
    edit_modal = True


class IlluminaSampleSequencingMetricsView(BaseView):

    column_list = [
        "flow_cell",
        "sample",
        "flow_cell_lane",
        "total_reads_in_lane",
        "base_passing_q30_percent",
        "base_mean_quality_score",
        "yield_",
        "yield_q30",
        "created_at",
    ]
    column_formatters = {
        "flow_cell": IlluminaFlowCellView.view_flow_cell_link,
        "sample": SampleView.view_sample_link,
    }
    column_searchable_list = ["sample.internal_id", "instrument_run.device.internal_id"]


class PacbioSmrtCellMetricsView(BaseView):
    """Admin view for Model.PacbioSMRTCell"""

    column_list = (
        "internal_id",
        "sequencing_run.run_name",
        "sequencing_run.run_id",
        "movie_name",
        "well",
        "plate",
        "hifi_reads",
        "hifi_yield",
        "hifi_mean_read_length",
        "hifi_median_read_quality",
        "percent_reads_passing_q30",
        "p0_percent",
        "p1_percent",
        "p2_percent",
        "started_at",
        "completed_at",
        "barcoded_hifi_reads",
        "barcoded_hifi_reads_percentage",
        "barcoded_hifi_yield",
        "barcoded_hifi_yield_percentage",
        "barcoded_hifi_mean_read_length",
    )
    column_formatters = {
        "internal_id": view_pacbio_sample_sequencing_metrics_link,
        "model": view_smrt_cell_model,
    }
    column_labels = {"sequencing_run.run_name": "Run Name", "sequencing_run.run_id": "Run ID"}
    column_default_sort = ("completed_at", True)
    column_searchable_list = [
        "device.internal_id",
        "movie_name",
        "sequencing_run.run_id",
        "sequencing_run.run_name",
    ]
    column_sortable_list = [
        ("internal_id", "device.internal_id"),
        "started_at",
        "completed_at",
    ]

    def delete_model(self, model):
        try:
            # Pacbio SMRT cells are only run once, so cascading to the run_device table is okay.
            self.session.delete(model.device)
            self.session.commit()
            return True
        except Exception as ex:
            if not self.handle_view_exception(ex):
                raise
            self.session.rollback()
            return False

    @staticmethod
    def view_smrt_cell_link(unused1, unused2, model, unused3):
        """column formatter to open this view"""
        del unused1, unused2, unused3
        return (
            Markup(
                "<a href='%s'>%s</a>"
                % (
                    url_for(
                        "pacbiosmrtcellmetrics.index_view",
                        search=model.instrument_run.device.internal_id,
                    ),
                    model.instrument_run.device.internal_id,
                )
            )
            if model.instrument_run.device
            else ""
        )


class PacbioSampleRunMetricsView(BaseView):

    column_filters = [
        "instrument_run.plate",
        "instrument_run.sequencing_run.run_id",
    ]
    column_formatters = {
        "smrt_cell": PacbioSmrtCellMetricsView.view_smrt_cell_link,
        "sample": SampleView.view_sample_link,
    }
    column_labels = {
        "instrument_run.plate": "Plate",
        "instrument_run.sequencing_run.run_id": "Run ID",
    }
    column_list = [
        "smrt_cell",
        "sample",
        "instrument_run.sequencing_run.run_id",
        "instrument_run.plate",
        "hifi_reads",
        "hifi_yield",
        "hifi_mean_read_length",
        "hifi_median_read_quality",
    ]
    column_searchable_list = [
        "sample.internal_id",
        "instrument_run.device.internal_id",
        "instrument_run.sequencing_run.run_id",
    ]
