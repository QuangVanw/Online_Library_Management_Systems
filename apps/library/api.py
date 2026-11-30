from django.contrib.auth import authenticate, login
from django.core.exceptions import ValidationError
from rest_framework import serializers, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action, api_view
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Book, Loan
from apps.books.views import catalog
from apps.borrowing.services import request_loan, transition

from .views import require_staff


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=4096, trim_whitespace=False, write_only=True)


class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ("id", "code", "isbn", "title", "authors", "category", "publisher", "year", "description", "shelf")


class LoanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Loan
        fields = ("id", "book", "reader", "copy", "status", "due_on", "returned_on", "renewals")
        read_only_fields = ("reader", "copy", "status", "due_on", "returned_on", "renewals")


@api_view(["POST"])
def api_login(request):
    SessionAuthentication().enforce_csrf(request)
    credentials = LoginSerializer(data=request.data)
    credentials.is_valid(raise_exception=True)
    user = authenticate(request, **credentials.validated_data)
    if user is None:
        return Response({"detail": "Thông tin đăng nhập không hợp lệ."}, status=400)
    login(request, user)
    return Response({"username": user.username, "role": user.role})


class BookAPI(viewsets.ModelViewSet):
    serializer_class = BookSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "patch", "put", "head", "options")

    def get_queryset(self):
        return catalog(self.request.query_params, self.request.user.library_staff)

    def create(self, request, *args, **kwargs):
        require_staff(request.user)
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        require_staff(request.user)
        return super().update(request, *args, **kwargs)


class LoanAPI(viewsets.ReadOnlyModelViewSet):
    serializer_class = LoanSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        queryset = Loan.objects.order_by("-pk")
        if not self.request.user.library_staff:
            queryset = queryset.filter(reader=self.request.user)
        return queryset

    def create(self, request):
        payload = LoanSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        book = payload.validated_data["book"]
        try:
            loan = request_loan(request.user, book.pk)
        except ValidationError as error:
            return Response({"detail": error.messages}, status=400)
        return Response(self.get_serializer(loan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="transition")
    def apply_transition(self, request, pk=None):
        loan = self.get_object()
        operation = serializers.CharField(max_length=20).run_validation(request.data.get("action"))
        try:
            loan = transition(request.user, loan.pk, operation)
        except ValidationError as error:
            return Response({"detail": error.messages}, status=400)
        return Response(self.get_serializer(loan).data)
