from django.db.models import Count, IntegerField, Subquery, Value
from django.db.models.functions import Coalesce


def scalar_count(queryset, group_by):
    return Coalesce(
        Subquery(
            queryset.order_by().values(group_by).annotate(c=Count('pk')).values('c')[:1],
            output_field=IntegerField(),
        ),
        Value(0),
    )
