{# Splits a label such as "00100  Helsinki keskusta (Helsinki)" into its parts. #}

{% macro postal_area_name(column) -%}
    trim(regexp_replace(substr({{ column }}, 6), '[(][^()]*[)][ ]*$', ''))
{%- endmacro %}

{% macro postal_area_municipality(column) -%}
    trim(regexp_replace(regexp_replace({{ column }}, '^.*[(]', ''), '[)][ ]*$', ''))
{%- endmacro %}
