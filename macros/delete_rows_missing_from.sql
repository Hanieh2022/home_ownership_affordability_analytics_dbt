{#
    An incremental merge adds and updates rows but never removes them. Use this as a
    post-hook to also remove rows that no longer exist upstream.
#}

{% macro delete_rows_missing_from(relation, key_columns) -%}
    {%- if is_incremental() -%}
        delete from {{ this }}
        where not exists (
            select 1
            from {{ relation }} as upstream
            where
                {%- for column in key_columns %}
                {{ "and " if not loop.first }}upstream.{{ column }} = {{ this }}.{{ column }}
                {%- endfor %}
        )
    {%- endif -%}
{%- endmacro %}
