{#
    Helpers for models that aggregate to region, municipality and postal area at once.
    They expect columns named municipality and postal_code.
#}

{% macro geography_level() -%}
    case
        when grouping(postal_code) = 0 then 'postal_area'
        when grouping(municipality) = 0 then 'municipality'
        else 'region'
    end
{%- endmacro %}

{% macro geography_id() -%}
    case
        when grouping(postal_code) = 0 then postal_code
        when grouping(municipality) = 0 then municipality
        else 'metro'
    end
{%- endmacro %}
