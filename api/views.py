from rest_framework import viewsets

from .models import Product
from .serializers import ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    """CRUD completo: GET/POST /api/products/  y  GET/PUT/PATCH/DELETE /api/products/<id>/"""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
