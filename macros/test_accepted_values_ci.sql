{% test accepted_values_ci(model, column_name, values) %}
select *
from {{ model }}
where {{ column_name }} is not null
  and lower(trim({{ column_name }})) not in (
    {% for v in values %}'{{ v | lower }}'{% if not loop.last %}, {% endif %}{% endfor %}
  )
{% endtest %}
