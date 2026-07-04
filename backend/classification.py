import config


def find_group(serialno, type_name):
    """Return the configured dashboard group for an endoscope."""
    for group in config.config['classify']:
        for filter_entry in group['filter']:
            if 'serialno' in filter_entry:
                if serialno == filter_entry['serialno']:
                    return group['name']
            if 'serialno_prefix' in filter_entry:
                if serialno.startswith(filter_entry['serialno_prefix']):
                    return group['name']
            if 'type' in filter_entry:
                if type_name == filter_entry['type']:
                    return group['name']
            if 'type_prefix' in filter_entry:
                if type_name.startswith(filter_entry['type_prefix']):
                    return group['name']
    return None


def is_kinderklinik(serialno, type_name):
    return find_group(serialno, type_name) == "Kinderklinik"
