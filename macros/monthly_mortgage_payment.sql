{# Monthly payment of an annuity loan. annual_rate_pct is in percent, e.g. 3.45. #}

{% macro monthly_mortgage_payment(loan, annual_rate_pct, term_years) -%}
    case
        when {{ annual_rate_pct }} = 0 then {{ loan }} / ({{ term_years }} * 12)
        else
            {{ loan }} * ({{ annual_rate_pct }} / 1200.0)
            / (1 - power(1 + {{ annual_rate_pct }} / 1200.0, -{{ term_years }} * 12))
    end
{%- endmacro %}
