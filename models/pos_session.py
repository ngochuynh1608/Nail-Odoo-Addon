# -*- coding: utf-8 -*-

from odoo import api, fields, models
import logging

_logger = logging.getLogger(__name__)


class PosSession(models.Model):
    _inherit = 'pos.session'

    def _load_pos_data(self, data):
        """Override to add commission nail custom data (Odoo 18+ API)"""
        result = super()._load_pos_data(data)
        
        # Get config
        config = self.config_id
        
        _logger.info("[pos_commission_nail] _load_pos_data called for session: %s, config: %s",
                     self.name, config.name)
        
        # Load technicians - filter by config if specified, otherwise all technicians
        domain = [('is_technician', '=', True)]
        if config.technician_ids:
            domain.append(('id', 'in', config.technician_ids.ids))
            _logger.info("[pos_commission_nail] Config %s has %s selected technicians: %s",
                        config.name, len(config.technician_ids), 
                        config.technician_ids.mapped('name'))
        else:
            # Load tất cả thợ có is_technician = True
            all_technicians = self.env['hr.employee'].search([('is_technician', '=', True)])
            _logger.info("[pos_commission_nail] Config %s: Loading all %s technicians: %s",
                        config.name, len(all_technicians), all_technicians.mapped('name'))
        
        technicians = self.env['hr.employee'].search_read(
            domain,
            ['id', 'name', 'barcode']
        )
        
        _logger.info("[pos_commission_nail] Loaded %s technicians for POS", len(technicians))
        for tech in technicians:
            _logger.info("[pos_commission_nail]   - %s (ID: %s)", tech['name'], tech['id'])
        
        # Add custom data to session data
        if result.get('data') and len(result['data']) > 0:
            custom_data = {
                'require_technician': config.require_technician,
                'commission_include_tip': config.commission_include_tip,
                'commission_rounding': config.commission_rounding,
                'technicians': technicians,
            }
            
            # Add to session record
            result['data'][0]['custom'] = custom_data
            
            # Also add to result root level for easier access
            result['custom'] = custom_data
            
            _logger.info("[pos_commission_nail] Added commission nail custom data to session")
            _logger.info("[pos_commission_nail]   - technicians: %s items", len(technicians))
        
        return result
