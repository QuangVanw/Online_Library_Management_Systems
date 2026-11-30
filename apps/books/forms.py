from uuid import uuid4

from django import forms

from apps.library.models import Book, BookCopy


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        exclude = ("archived",)

    def clean_cover(self):
        cover = self.cleaned_data.get("cover")
        if cover and "cover" in self.changed_data:
            extensions = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
            extension = extensions.get(cover.image.format)
            if cover.size > 5 * 1024 * 1024 or extension is None:
                raise forms.ValidationError("Chọn ảnh JPEG, PNG hoặc WebP tối đa 5 MB.")
            cover.name = f"{uuid4().hex}.{extension}"
        return cover


class CopyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["book"].disabled = True
        else:
            self.fields["book"].queryset = Book.objects.filter(archived=False).order_by("title")

    class Meta:
        model = BookCopy
        fields = ("book", "barcode")
