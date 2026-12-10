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
        guper_person_id cacheado, retorna direto o personId.
        """
        self.ensure_one()
        if id_field is None:
            id_field = (self.env['ir.config_parameter'].sudo()
                        .get_param('guper.client_id_field', 'phone'))
        if self.guper_person_id:
            try:
                return int(self.guper_person_id)
            except (ValueError, TypeError):
                pass

        if id_field == 'email':
            key, value = 'email', (self.email or '').strip().lower()
        elif id_field == 'document':
            # TODO(guper): usar campo l10n da instancia (RFC/CPF) se aplicar.
            key, value = 'document', self._guper_digits(self.vat)
        else:  # phone (padrao) - getattr compat com versoes sem mobile.
            key = 'cellphone'
            raw = getattr(self, 'mobile', False) or self.phone or ''
            country_calling_code = None
            try:
                import phonenumbers
                parsed = phonenumbers.parse(raw, self.country_id.code or None)
                value = str(parsed.national_number)
                country_calling_code = parsed.country_code
            except Exception:
                value = self._guper_digits(raw)

        if not value:
            return None

        client = {key: value}
        if key == 'cellphone' and country_calling_code:
            client['countryCallingCode'] = country_calling_code

        # Campos complementares: telefone e email quando preenchidos e nao
        # sao o identificador principal.
        if key != 'cellphone':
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

        if key != 'email':
            email_val = (self.email or '').strip().lower()
            if email_val:
                client['email'] = email_val

        if self.ref:
            client['id'] = self.ref
        if self.name:
            client['name'] = self.name
        return client

    def _guper_cache_person(self, person_id):
        if person_id and str(person_id) != (self.guper_person_id or ''):
            self.sudo().write({'guper_person_id': str(person_id)})
