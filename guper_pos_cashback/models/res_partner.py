import re

from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    guper_person_id = fields.Char(
        string="Guper Person ID", index=True, copy=False,
        help="Cache do personId do Guper resolvido pelo celular/documento.")

    def _guper_digits(self, value):
        return re.sub(r'\D', '', value or '')

    def _guper_client_dict(self, id_field=None):
        """Monta o objeto `client` do reward-by-order a partir do partner.

        id_field ('phone'|'email'|'document') define qual campo e enviado como
        identificador principal. Se None, le do parametro global
        'guper.client_id_field' (default 'phone'). Se ja houver
        guper_person_id cacheado, inclui personId no dict para o Guper
        identificar o cliente e atualizar os campos caso tenham mudado.
        """
        self.ensure_one()
        if id_field is None:
            id_field = (self.env['ir.config_parameter'].sudo()
                        .get_param('guper.client_id_field', 'phone'))

        cached_person_id = None
        if self.guper_person_id:
            try:
                cached_person_id = int(self.guper_person_id)
            except (ValueError, TypeError):
                pass

        # Identificador principal (usado para retornar None se ausente).
        if id_field == 'email':
            primary_key = 'email'
            primary_val = (self.email or '').strip().lower()
        elif id_field == 'document':
            primary_key = 'document'
            primary_val = self._guper_digits(self.vat)
        else:  # phone (padrao)
            primary_key = 'cellphone'
            raw = getattr(self, 'mobile', False) or self.phone or ''
            primary_val = self._guper_digits(raw)

        if not primary_val:
            return None

        client = {}

        # Telefone (sempre, se preenchido).
        raw_phone = getattr(self, 'mobile', False) or self.phone or ''
        if raw_phone:
            phone_cc = None
            try:
                import phonenumbers
                parsed = phonenumbers.parse(raw_phone, self.country_id.code or None)
                phone_val = str(parsed.national_number)
                phone_cc = parsed.country_code
            except Exception:
                phone_val = self._guper_digits(raw_phone)
            if phone_val:
                client['cellphone'] = phone_val
                if phone_cc:
                    client['countryCallingCode'] = phone_cc

        # Email (sempre, se preenchido).
        email_val = (self.email or '').strip().lower()
        if email_val:
            client['email'] = email_val

        # Documento (sempre, se preenchido).
        doc_val = self._guper_digits(self.vat)
        if doc_val:
            client['document'] = doc_val

        # Garante que o identificador principal esta presente (pode ja estar).
        if primary_key == 'cellphone' and 'cellphone' not in client:
            client['cellphone'] = primary_val
        elif primary_key == 'email' and 'email' not in client:
            client['email'] = primary_val
        elif primary_key == 'document' and 'document' not in client:
            client['document'] = primary_val

        if self.ref:
            client['id'] = self.ref
        if self.name:
            client['name'] = self.name
        if cached_person_id:
            client['personId'] = cached_person_id
        return client

    def _guper_cache_person(self, person_id):
        if person_id and str(person_id) != (self.guper_person_id or ''):
            self.sudo().write({'guper_person_id': str(person_id)})
