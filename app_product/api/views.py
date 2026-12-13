from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser, BasePermission
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework.permissions import IsAuthenticated
from app_product.models import DiscountCode
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from django.db.models import Q, Prefetch, Exists, OuterRef


from decimal import Decimal, InvalidOperation
from django.db import IntegrityError ,transaction


from app_product.models import (
    Brand,Category,Sport, Product, ProductImage,
    ProductColor, ProductSize, ProductMaterial,
    ProductOption, Discount
)
from app_product.api.serializers import (
    BrandSerializer,CategorySerializer,SportSerializer, ProductSerializer, ProductDetailSerializer,
    ProductColorSerializer, ProductSizeSerializer,DiscountProductSerializer,
    ProductMaterialSerializer, ProductOptionCreateSerializer, DiscountSerializer ,DiscountCodeSerializer, DiscountCodeApplySerializer ,ProductImageReadSerializer,
    ProductImageUploadSerializer,CategoryTreeSerializer
)

class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
        )

@swagger_auto_schema(
    method='get',
    operation_summary="List active brands",
    operation_description="Returns all active brands.",
    responses={200: BrandSerializer(many=True)}
)
@api_view(['GET'])
def brand_list(request):
    brands = Brand.objects.filter(
        is_active=True
    ).order_by('name')

    serializer = BrandSerializer(brands, many=True)
    return Response({
        "data": serializer.data,
    })

@swagger_auto_schema(
    method='get',
    operation_summary="List active sports",
    operation_description="Returns all active sports for product filtering.",
    responses={200: SportSerializer(many=True)}
)
@api_view(['GET'])
def sport_list(request):
    sports = Sport.objects.filter(
        is_active=True
    ).order_by('name')

    serializer = SportSerializer(
        sports,
        many=True
    )

    return Response({
        "data": serializer.data,
        "message": "Sports retrieved successfully"
    })
# ---------- Category ----------

@swagger_auto_schema(
    method='get',
    operation_summary="List categories with nested subcategories",
    operation_description=(
        "Returns root categories with all nested subcategories. "
        "Omit parent or use ?parent=null to get the complete tree "
        "starting from root categories. "
        "Pass ?parent=<id> to get that category's direct children "
        "with all their nested descendants."
    ),
    manual_parameters=[
        openapi.Parameter(
            'parent',
            openapi.IN_QUERY,
            description=(
                "Optional parent category ID. "
                "Omit it or use 'null' for root categories and their trees."
            ),
            type=openapi.TYPE_STRING,
            required=False,
        ),
    ],
    responses={200: CategoryTreeSerializer(many=True)}
)
@api_view(['GET'])
def category_list(request):
    parent_id = request.query_params.get('parent')

    if parent_id is None or parent_id == 'null':
        categories = Category.objects.filter(
            parent__isnull=True,
            is_active=True
        ).order_by('id')

    else:
        if not parent_id.isdigit():
            return Response(
                {'error': 'parent must be a valid category ID.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        parent_category = get_object_or_404(
            Category,
            pk=int(parent_id),
            is_active=True
        )

        categories = Category.objects.filter(
            parent=parent_category,
            is_active=True
        ).order_by('id')

    serializer = CategoryTreeSerializer(
        categories,
        many=True
    )

    return Response({
        "data": serializer.data,
        "message": "Category tree retrieved successfully"
    })
@swagger_auto_schema(
    method='get',
    operation_summary="Get category detail",
    operation_description="Returns the details of a single category by its id.",
    responses={200: CategorySerializer, 404: "Category not found"}
)
@api_view(['GET'])
def category_detail(request, pk):
    category = get_object_or_404(Category, pk=pk, is_active=True)
    serializer = CategorySerializer(category)
    return Response({"data": serializer.data, "message": "Category retrieved successfully"})


@swagger_auto_schema(
    method='post',
    operation_summary="Create a new category",
    operation_description="Creates a new category. Pass a 'parent' id to create it as a subcategory. Only accessible by admin users.",
    request_body=CategorySerializer,
    responses={201: CategorySerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def category_create(request):
    serializer = CategorySerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Category created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='put',
    operation_summary="Update a category",
    operation_description="Updates all fields of an existing category. Only accessible by admin users.",
    request_body=CategorySerializer,
    responses={200: CategorySerializer, 400: "Invalid data", 404: "Category not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk)
    serializer = CategorySerializer(category, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Category updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a category",
    operation_description=(
        "Deletes a category. Only Super Admin can delete. "
        "Categories with products or subcategories cannot be deleted."
    ),
    responses={
        204: "Category deleted successfully",
        404: "Category not found",
        409: "Category has products or subcategories",
    }
)
@api_view(['DELETE'])
@permission_classes([IsSuperAdmin])
def category_delete(request, pk):
    category = get_object_or_404(
        Category,
        pk=pk,
    )

    if (
        category.products.exists()
        or category.subcategories.exists()
    ):
        return Response(
            {
                "error": (
                    "This category cannot be deleted while "
                    "it has products or subcategories. "
                    "Move the products or subcategories first."
                )
            },
            status=status.HTTP_409_CONFLICT
        )

    category.delete()

    return Response(
        status=status.HTTP_204_NO_CONTENT
    )
# ---------- Product ----------
@swagger_auto_schema(
    method='get',
    operation_summary="List products with pagination",
    operation_description=(
        "Returns active products with optional category, "
        "brand, and gender filters. 10 products per page."
    ),
    manual_parameters=[
        openapi.Parameter(
            'category', openapi.IN_QUERY,
            description="Filter by category ID",
            type=openapi.TYPE_INTEGER,
        ),
        openapi.Parameter(
            'brand',
            openapi.IN_QUERY,
            description="Filter by one or multiple brand IDs. Example: brand=1&brand=2",
            type=openapi.TYPE_ARRAY,
            items=openapi.Items(type=openapi.TYPE_INTEGER),
            collection_format='multi',
            ),
        openapi.Parameter(
            'gender',
            openapi.IN_QUERY,
            description="Filter by one or multiple genders. Example: gender=women&gender=men",
            type=openapi.TYPE_ARRAY,
            items=openapi.Items(type=openapi.TYPE_STRING),
            collection_format='multi',
        ),
        openapi.Parameter(
            'page', openapi.IN_QUERY,
            description="Page number",
            type=openapi.TYPE_INTEGER,
        ),
        openapi.Parameter(
            'sport',
            openapi.IN_QUERY,
            description="Filter by one or multiple sport IDs. Example: sport=1&sport=2",
            type=openapi.TYPE_ARRAY,
            items=openapi.Items(type=openapi.TYPE_INTEGER),
            collection_format='multi',
        ),
        openapi.Parameter(
            'min_retail_price',
            openapi.IN_QUERY,
            description="Minimum retail price",
            type=openapi.TYPE_NUMBER,
        ),
        openapi.Parameter(
            'max_retail_price',
            openapi.IN_QUERY,
            description="Maximum retail price",
            type=openapi.TYPE_NUMBER,
        ),
        openapi.Parameter(
            'min_wholesale_price',
            openapi.IN_QUERY,
            description="Minimum wholesale price",
            type=openapi.TYPE_NUMBER,
        ),
        openapi.Parameter(
            'max_wholesale_price',
            openapi.IN_QUERY,
            description="Maximum wholesale price",
            type=openapi.TYPE_NUMBER,
        ),
    ],
    responses={200: ProductSerializer(many=True)}
)
@api_view(['GET'])
def product_list(request):
    products = Product.objects.filter(
        is_active=True
    ).order_by('id')

    category = request.query_params.get('category')
    if category:
        products = products.filter(category_id=category)

    brand_values = request.query_params.getlist('brand')

    brand_values = [
        value.strip()
        for item in brand_values
        for value in item.split(',')
        if value.strip()
    ]

    if brand_values:
        try:
            brand_ids = [int(value) for value in brand_values]
        except (TypeError, ValueError):
            return Response(
                {'error': 'brand must contain valid brand IDs.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        products = products.filter(
            brand_id__in=brand_ids
        ).distinct()
    gender_values = request.query_params.getlist('gender')

    gender_values = [
        value.strip()
        for item in gender_values
        for value in item.split(',')
        if value.strip()
    ]

    if gender_values:
        products = products.filter(gender__in=gender_values)


    # Multiple sports filter
    sport_values = request.query_params.getlist("sport")

    sport_values = [
        value.strip()
        for item in sport_values
        for value in item.split(",")
        if value.strip()
    ]

    if sport_values:
        try:
            sport_ids = list(set(int(value) for value in sport_values))

            if any(sport_id <= 0 for sport_id in sport_ids):
                raise ValueError

        except (TypeError, ValueError):
            return Response(
                {"error": "sport must contain valid sport IDs."},
                status=status.HTTP_400_BAD_REQUEST
            )

        active_sport_ids = set(
            Sport.objects.filter(
                id__in=sport_ids,
                is_active=True
            ).values_list("id", flat=True)
        )

        if active_sport_ids != set(sport_ids):
            return Response(
                {"error": "One or more selected sports are invalid or inactive."},
                status=status.HTTP_400_BAD_REQUEST
            )

        products = products.filter(
            sport__id__in=sport_ids
        ).distinct()

        # Retail and wholesale price filters

    price_parameters = [
        ("min_retail_price", "retail_price", "gte"),
        ("max_retail_price", "retail_price", "lte"),
        ("min_wholesale_price", "wholesale_price", "gte"),
        ("max_wholesale_price", "wholesale_price", "lte"),
    ]

    price_values = {}

    for parameter, field, lookup in price_parameters:
        raw_value = request.query_params.get(parameter)

        if raw_value is None or not raw_value.strip():
            continue

        try:
            value = Decimal(raw_value.strip())

            if not value.is_finite() or value < 0:
                raise ValueError

        except (InvalidOperation, TypeError, ValueError):
            return Response(
                {"error": f"{parameter} must be a valid non-negative number."},
                status=status.HTTP_400_BAD_REQUEST
            )

        price_values[parameter] = value

    # Validate minimum and maximum price ranges

    price_ranges = [
        ("min_retail_price", "max_retail_price"),
        ("min_wholesale_price", "max_wholesale_price"),
    ]

    for min_param, max_param in price_ranges:
        minimum = price_values.get(min_param)
        maximum = price_values.get(max_param)

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            return Response(
                {"error": f"{min_param} cannot be greater than {max_param}."},
                status=status.HTTP_400_BAD_REQUEST
            )

    # Apply all price conditions to the SAME active ProductOption queryset.
    # This ensures all price filters match one and the same product option.

    if price_values:
        matching_options = ProductOption.objects.filter(
            product__in=products,
            product__is_active=True,
            is_active=True,
        )

        for parameter, field, lookup in price_parameters:
            if parameter in price_values:
                matching_options = matching_options.filter(
                    **{f"{field}__{lookup}": price_values[parameter]}
                )

        products = products.filter(
            id__in=matching_options.values("product_id")
        ).distinct()
    paginator = Paginator(products, 10)

    raw_page_number = request.query_params.get('page', '1')

    try:
        page_number = int(raw_page_number)
    except (TypeError, ValueError):
        return Response(
            {'error': 'page must be a positive integer.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if page_number < 1:
        return Response(
            {'error': 'page must be a positive integer.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if page_number > paginator.num_pages:
        return Response({
            "count": paginator.count,
            "total_pages": paginator.num_pages,
            "current_page": page_number,
            "data": [],
            "message": "No products found on this page.",
        })

    page_obj = paginator.page(page_number)

    serializer = ProductSerializer(
        page_obj.object_list,
        many=True,
        context={'request': request}
    )

    return Response({
        "count": paginator.count,
        "total_pages": paginator.num_pages,
        "current_page": page_obj.number,
        "data": serializer.data,
        "message": "Product list retrieved successfully",
    })
@swagger_auto_schema(
    method='post',
    operation_summary="Advanced product search",
    operation_description=(
        "Search products by name, category, brand, gender, "
        "color, size, material, price range, and active discount. "
        "Returns a maximum of 4 products without pagination."
    ),
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING),
            'category': openapi.Schema(type=openapi.TYPE_INTEGER),
            'brand': openapi.Schema(
            type=openapi.TYPE_ARRAY,
            items=openapi.Items(type=openapi.TYPE_INTEGER),
            description='Select one or multiple brand IDs',
            ),
            'gender': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_STRING),
                description="Select one or multiple genders: women, men, unisex",
            ),
            'color': openapi.Schema(type=openapi.TYPE_INTEGER),
            'size': openapi.Schema(type=openapi.TYPE_INTEGER),
            'material': openapi.Schema(type=openapi.TYPE_INTEGER),
            'price_type': openapi.Schema(
                type=openapi.TYPE_STRING,
                enum=['wholesale', 'retail'],
                default='wholesale',
            ),
            'min_price': openapi.Schema(type=openapi.TYPE_NUMBER),
            'max_price': openapi.Schema(type=openapi.TYPE_NUMBER),
            'has_discount': openapi.Schema(type=openapi.TYPE_BOOLEAN),
        },
    ),
)
@api_view(['POST'])
def product_search(request):
    data = request.data

    # Normalize empty values
    def clean(value):
        if isinstance(value, str):
            value = value.strip()
            return value if value else None
        return value

    name = clean(data.get('name'))
    category = clean(data.get('category'))
    brand = data.get('brand')

    if isinstance(brand, (str, int)):
        brand_values = [
            value.strip()
            for value in str(brand).split(',')
            if value.strip()
        ]
    elif isinstance(brand, list):
        brand_values = [
            str(value).strip()
            for value in brand
            if str(value).strip()
        ]
    else:
        brand_values = []
    gender = data.get('gender')

    if isinstance(gender, str):
        gender_values = [
            value.strip()
            for value in gender.split(',')
            if value.strip()
        ]
    elif isinstance(gender, list):
        gender_values = [
            value.strip()
            for value in gender
            if isinstance(value, str) and value.strip()
        ]
    else:
        gender_values = []
    color = clean(data.get('color'))
    size = clean(data.get('size'))
    material = clean(data.get('material'))
    min_price = clean(data.get('min_price'))
    max_price = clean(data.get('max_price'))
    has_discount = data.get('has_discount')

    search_values = [
        name, category, brand_values or None, gender_values or None,
        color, size, material, min_price,
        max_price, has_discount,
    ]

    if all(value is None for value in search_values):
        return Response({
            'data': [],
            'categories': [],
            'message': 'Please provide at least one search filter.'
        })

    products = Product.objects.filter(is_active=True)

    # Basic filters
    if name:
        products = products.filter(
            Q(name__icontains=name) |
            Q(brand__name__icontains=name)
        )

    if category is not None:
        products = products.filter(category_id=category)

    if brand_values:
        try:
            brand_ids = [int(value) for value in brand_values]
        except (TypeError, ValueError):
            return Response(
                {'error': 'brand must contain valid brand IDs.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        products = products.filter(
            brand_id__in=brand_ids
        )
    
    if gender_values:
        products = products.filter(gender__in=gender_values)
    # Product option filters
    options = ProductOption.objects.filter(
        is_active=True,
        product__is_active=True,
    )

    if color is not None:
        options = options.filter(color_id=color)

    if size is not None:
        options = options.filter(size_id=size)

    if material is not None:
        options = options.filter(material_id=material)

    # Price range
    price_type = data.get('price_type', 'wholesale')

    if price_type not in ('wholesale', 'retail'):
        return Response(
            {'error': 'price_type must be wholesale or retail.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if min_price is not None or max_price is not None:
        try:
            min_value = (
                Decimal(str(min_price))
                if min_price is not None else None
            )

            max_value = (
                Decimal(str(max_price))
                if max_price is not None else None
            )

            if (
                min_value is not None and min_value < 0
            ) or (
                max_value is not None and max_value < 0
            ):
                raise ValueError

            if (
                min_value is not None
                and max_value is not None
                and min_value > max_value
            ):
                return Response(
                    {'error': 'min_price cannot exceed max_price.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except (InvalidOperation, ValueError, TypeError):
            return Response(
                {'error': 'Enter valid non-negative prices.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        price_field = (
            'wholesale_price'
            if price_type == 'wholesale'
            else 'retail_price'
        )

        if min_value is not None:
            options = options.filter(
                **{f'{price_field}__gte': min_value}
            )

        if max_value is not None:
            options = options.filter(
                **{f'{price_field}__lte': max_value}
            )

    # Discount filter
    if has_discount is not None:

        if not isinstance(has_discount, bool):
            return Response(
                {'error': 'has_discount must be true or false.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()

        discounted_ids = Discount.objects.filter(
            start_at__lte=now,
            end_at__gte=now,
        ).values_list('product_id', flat=True)

        if has_discount:
            options = options.filter(
                product_id__in=discounted_ids
            )
        else:
            options = options.exclude(
                product_id__in=discounted_ids
            )

    # Apply option filters to products
    option_filters = (
        color,
        size,
        material,
        min_price,
        max_price,
        has_discount,
    )

    if any(value is not None for value in option_filters):
        products = products.filter(
            id__in=options.values('product_id')
        )


    # Order and remove duplicates
    products = products.order_by('id').distinct()

    # Categories of matched products
    categories_data = []

    if name or brand:
        matched_category_ids = (
            products
            .filter(category__isnull=False)
            .values_list('category_id', flat=True)
            .distinct()
        )

        categories_qs = (
            Category.objects
            .filter(
                id__in=matched_category_ids,
                is_active=True,
            )
            .order_by('name')
        )

        categories_data = CategorySerializer(
            categories_qs,
            many=True,
            context={'request': request},
        ).data

    # Return maximum 4 products
    products = products[:4]

    serializer = ProductSerializer(
        products,
        many=True,
        context={'request': request},
    )

    return Response({
        'data': serializer.data,
        'categories': categories_data,
        'message': 'Products retrieved successfully',
    })
@swagger_auto_schema(
    method="get",
    operation_summary="Get product detail",
    operation_description=(
    
    "Returns product details including brand, attributes, "
    "images grouped by color, and all active variants "
    "with retail and wholesale pricing and discounts."),
    
    responses={
        200: ProductDetailSerializer,
        404: "Product not found",
    },
)
@api_view(["GET"])
def product_detail(request, pk):
    product = get_object_or_404(
        Product,
        pk=pk,
        is_active=True,
    )

    serializer = ProductDetailSerializer(
        product,
        context={
            "request": request,
        },
    )

    return Response({
        "data": serializer.data,
        "message": "Product retrieved successfully",
    })
@swagger_auto_schema(
    method='get',
    operation_summary="Get related products",
    operation_description="Returns other active products from the same category, excluding the product itself.",
    responses={200: ProductSerializer(many=True)}
)
@api_view(['GET'])
def product_related(request, pk):
    product = get_object_or_404(Product, pk=pk)
    related_products = Product.objects.filter(
        category=product.category, is_active=True
    ).exclude(id=product.id)
    serializer = ProductSerializer(
        related_products,
        many=True,
        context={'request': request}
)
    return Response({"data": serializer.data, "message": "Related products retrieved successfully"})


@swagger_auto_schema(
    method='post',
    operation_summary="Create a new product",
    operation_description="Creates a new product. Images and options are added separately after creation. Only accessible by admin users.",
    request_body=ProductSerializer,
    responses={201: ProductSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def product_create(request):
    serializer = ProductSerializer(
        data=request.data,
        context={'request': request}
)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='put',
    operation_summary="Update a product",
    operation_description="Updates the main information of an existing product. Only accessible by admin users.",
    request_body=ProductSerializer,
    responses={200: ProductSerializer, 400: "Invalid data", 404: "Product not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    serializer = ProductSerializer(
        product,
        data=request.data,
        context={'request': request}
)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a product",
    operation_description="Deletes a product and its images and options (cascade delete). Only accessible by admin users.",
    responses={204: "Product deleted successfully", 404: "Product not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(
    method='patch',
    operation_summary="Change product status",
    operation_description="Toggles the active/inactive status of a product. Only accessible by admin users.",
    responses={200: ProductSerializer, 404: "Product not found"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def product_change_status(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save()
    serializer = ProductSerializer(
        product,
        context={'request': request}
)
    return Response({"data": serializer.data, "message": "Product status updated successfully"})


# ---------- Product Image ----------

@swagger_auto_schema(
    method='post',
    operation_summary="Add an image to a product option",
    operation_description=(
        "Uploads an image for an existing ProductOption. "
        "The product field must contain a ProductOption ID."
    ),
    consumes=['multipart/form-data'],
    request_body=ProductImageUploadSerializer,
    responses={
        201: ProductImageReadSerializer,
        400: "Invalid data",
    },
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
def product_image_create(request):
    serializer = ProductImageUploadSerializer(
        data=request.data,
        context={'request': request}
    )

    if serializer.is_valid():
        image = serializer.save()

        output = ProductImageReadSerializer(
            image,
            context={'request': request}
        )

        return Response(
        {"data": output.data, "message": "Product image created successfully"},
        status=status.HTTP_201_CREATED
        )
       

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )

@swagger_auto_schema(
    method='put',
    operation_summary="Update a product option image",
    consumes=['multipart/form-data'],
    request_body=ProductImageUploadSerializer,
    responses={
        200: ProductImageReadSerializer,
        400: "Invalid data",
        404: "Image not found",
    },
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
def product_image_update(request, pk):
    image = get_object_or_404(ProductImage, pk=pk)

    serializer = ProductImageUploadSerializer(
        image,
        data=request.data,
        partial=True,
        context={'request': request}
    )

    if serializer.is_valid():
        image = serializer.save()

        output = ProductImageReadSerializer(
            image,
            context={'request': request}
        )

        return Response({"data": output.data, "message": "Product image updated successfully"})

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )
@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a product image",
    responses={
        204: "Image deleted successfully",
        404: "Image not found",
    },
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_image_delete(request, pk):
    image = get_object_or_404(ProductImage, pk=pk)
    image.delete()

    return Response(status=status.HTTP_204_NO_CONTENT)

# ---------- Product Color ----------

@swagger_auto_schema(method='post', operation_summary="Create a color", operation_description="Creates a new reusable color. Only accessible by admin users.", request_body=ProductColorSerializer, responses={201: ProductColorSerializer, 400: "Invalid data"})
@api_view(['POST'])
@permission_classes([IsAdminUser])
def product_color_create(request):
    serializer = ProductColorSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product color created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='put', operation_summary="Update a color", operation_description="Updates an existing color. Only accessible by admin users.", request_body=ProductColorSerializer, responses={200: ProductColorSerializer, 400: "Invalid data", 404: "Color not found"})
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def product_color_update(request, pk):
    color = get_object_or_404(ProductColor, pk=pk)
    serializer = ProductColorSerializer(color, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product color updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='delete', operation_summary="Delete a color", operation_description="Deletes a color. Only accessible by admin users. Deletion is blocked if any option still uses this color.", responses={204: "Color deleted successfully", 404: "Color not found"})
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_color_delete(request, pk):
    color = get_object_or_404(ProductColor, pk=pk)
    color.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- Product Size ----------

@swagger_auto_schema(method='post', operation_summary="Create a size", operation_description="Creates a new reusable size. Only accessible by admin users.", request_body=ProductSizeSerializer, responses={201: ProductSizeSerializer, 400: "Invalid data"})
@api_view(['POST'])
@permission_classes([IsAdminUser])
def product_size_create(request):
    serializer = ProductSizeSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product size created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='put', operation_summary="Update a size", operation_description="Updates an existing size. Only accessible by admin users.", request_body=ProductSizeSerializer, responses={200: ProductSizeSerializer, 400: "Invalid data", 404: "Size not found"})
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def product_size_update(request, pk):
    size = get_object_or_404(ProductSize, pk=pk)
    serializer = ProductSizeSerializer(size, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product size updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='delete', operation_summary="Delete a size", operation_description="Deletes a size. Only accessible by admin users. Deletion is blocked if any option still uses this size.", responses={204: "Size deleted successfully", 404: "Size not found"})
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_size_delete(request, pk):
    size = get_object_or_404(ProductSize, pk=pk)
    size.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- Product Material ----------

@swagger_auto_schema(method='post', operation_summary="Create a material", operation_description="Creates a new reusable material. Only accessible by admin users.", request_body=ProductMaterialSerializer, responses={201: ProductMaterialSerializer, 400: "Invalid data"})
@api_view(['POST'])
@permission_classes([IsAdminUser])
def product_material_create(request):
    serializer = ProductMaterialSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product material created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='put', operation_summary="Update a material", operation_description="Updates an existing material. Only accessible by admin users.", request_body=ProductMaterialSerializer, responses={200: ProductMaterialSerializer, 400: "Invalid data", 404: "Material not found"})
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def product_material_update(request, pk):
    material = get_object_or_404(ProductMaterial, pk=pk)
    serializer = ProductMaterialSerializer(material, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Product material updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='delete', operation_summary="Delete a material", operation_description="Deletes a material. Only accessible by admin users. Deletion is blocked if any option still uses this material.", responses={204: "Material deleted successfully", 404: "Material not found"})
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_material_delete(request, pk):
    material = get_object_or_404(ProductMaterial, pk=pk)
    material.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- Product Option ----------

@swagger_auto_schema(
    method='post',
    operation_summary="Add an option to a product",
    operation_description="Adds a purchasable option (a specific color, size, and material combination) with price and stock. Each combination must be unique per product.",
    request_body=ProductOptionCreateSerializer,
    responses={201: ProductOptionCreateSerializer, 400: "Invalid data or duplicate combination"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def product_option_create(request):
    serializer = ProductOptionCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            serializer.save()
    except IntegrityError:
        return Response(
            {"error": "This color, size, and material combination already exists for this product."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response({"data": serializer.data, "message": "Product option created successfully"}, status=status.HTTP_201_CREATED)
    
@swagger_auto_schema(
    method='put',
    operation_summary="Update a product option",
    operation_description="Updates an existing product option. Only accessible by admin users.",
    request_body=ProductOptionCreateSerializer,
    responses={200: ProductOptionCreateSerializer, 400: "Invalid data", 404: "Option not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def product_option_update(request, pk):
    option = get_object_or_404(ProductOption, pk=pk)
    serializer = ProductOptionCreateSerializer(
        option,
        data=request.data,
        partial=True,
    )
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            serializer.save()
    except IntegrityError:
        return Response(
            {"error": "This color, size, and material combination already exists for this product."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response({"data": serializer.data, "message": "Product option updated successfully"})

@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a product option",
    operation_description="Deletes a single product option. Only accessible by admin users.",
    responses={204: "Option deleted successfully", 404: "Option not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def product_option_delete(request, pk):
    option = get_object_or_404(ProductOption, pk=pk)
    option.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(
    method='patch',
    operation_summary="Update stock quantity",
    operation_description="Updates only the stock quantity of a specific option. Only accessible by admin users.",
    responses={200: ProductOptionCreateSerializer, 400: "Invalid data", 404: "Option not found"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def product_option_update_stock(request, pk):
    option = get_object_or_404(ProductOption, pk=pk)
    stock = request.data.get('stock')

    if stock is None:
        return Response(
            {"error": "stock field is required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        stock = int(stock)
    except (TypeError, ValueError):
        return Response(
            {"error": "stock must be an integer."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if stock < 0:
        return Response(
            {"error": "stock cannot be negative."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    option.stock = stock
    option.save(update_fields=['stock'])
    serializer = ProductOptionCreateSerializer(option)
    return Response({"data": serializer.data, "message": "Product option stock updated successfully"})

@swagger_auto_schema(
    method='patch',
    operation_summary="Update option prices",
    operation_description="Updates the retail and/or wholesale price of a specific option. Only accessible by admin users.",
    responses={200: ProductOptionCreateSerializer, 400: "Invalid data", 404: "Option not found"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def product_option_update_price(request, pk):
    option = get_object_or_404(ProductOption, pk=pk)
    retail_price = request.data.get('retail_price')
    wholesale_price = request.data.get('wholesale_price')

    if retail_price is None and wholesale_price is None:
        return Response(
            {"error": "at least one of retail_price or wholesale_price is required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if retail_price is not None:
        try:
            retail_price = Decimal(str(retail_price))
        except (InvalidOperation, TypeError, ValueError):
            return Response(
                {"error": "retail_price must be a valid number."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if retail_price < 0:
            return Response(
                {"error": "retail_price cannot be negative."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        option.retail_price = retail_price

    if wholesale_price is not None:
        try:
            wholesale_price = Decimal(str(wholesale_price))
        except (InvalidOperation, TypeError, ValueError):
            return Response(
                {"error": "wholesale_price must be a valid number."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if wholesale_price < 0:
            return Response(
                {"error": "wholesale_price cannot be negative."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        option.wholesale_price = wholesale_price

    option.save(update_fields=['retail_price', 'wholesale_price'])
    serializer = ProductOptionCreateSerializer(option)
    return Response({"data": serializer.data, "message": "Product option prices updated successfully"})

# ---------- Discount ----------

@swagger_auto_schema(
    method='get',
    operation_summary="List products with active discounts",
    operation_description=(
        "Returns active products that have at least one active "
        "discount on an active product option. Only discounted "
        "active options are included."
    ),
    responses={200: DiscountProductSerializer(many=True)}
)
@api_view(['GET'])
def discount_product_list(request):
    now = timezone.now()

    # Only active options with discounts valid at the current time.
    discounted_options = (
        ProductOption.objects.filter(
            is_active=True,
            discounts__start_at__lte=now,
            discounts__end_at__gte=now,
        )
        .select_related(
            "product",
            "color",
            "size",
            "material",
        )
        .prefetch_related(
            "images",
            "discounts",
        )
        .distinct()
        .order_by("id")
    )

    # Check whether each product has at least one valid option.
    active_discounted_options = ProductOption.objects.filter(
        product_id=OuterRef("pk"),
        is_active=True,
        discounts__start_at__lte=now,
        discounts__end_at__gte=now,
    )

    products = (
        Product.objects.filter(is_active=True)
        .filter(Exists(active_discounted_options))
        .order_by("id")
        .prefetch_related(
            Prefetch(
                "options",
                queryset=discounted_options,
                to_attr="discounted_options",
            )
        )
    )

    serializer = DiscountProductSerializer(
        products,
        many=True,
        context={"request": request},
    )

    return Response({
        "data": serializer.data,
        "message": "Discount product list retrieved successfully",
    })
@swagger_auto_schema(
    method='post',
    operation_summary="Create a new discount",
    operation_description="Creates a new discount for a specific product option, including type (percentage/fixed) and expiration date. Only accessible by admin users.",
    request_body=DiscountSerializer,
    responses={201: DiscountSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def discount_create(request):
    serializer = DiscountSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Discount created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='put',
    operation_summary="Update a discount",
    operation_description="Updates all fields of an existing discount. Only accessible by admin users.",
    request_body=DiscountSerializer,
    responses={200: DiscountSerializer, 400: "Invalid data", 404: "Discount not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def discount_update(request, pk):
    discount = get_object_or_404(Discount, pk=pk)
    serializer = DiscountSerializer(discount, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Discount updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a discount",
    operation_description="Deletes a discount permanently. Only accessible by admin users.",
    responses={204: "Discount deleted successfully", 404: "Discount not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def discount_delete(request, pk):
    discount = get_object_or_404(Discount, pk=pk)
    discount.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(
    method='post',
    operation_summary="Create a discount code",
    operation_description="Creates a new single-use discount code for the whole cart. Only accessible by admin users.",
    request_body=DiscountCodeSerializer,
    responses={201: DiscountCodeSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def discount_code_create(request):
    serializer = DiscountCodeSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Discount code created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='put',
    operation_summary="Update a discount code",
    operation_description="Updates an existing discount code. Only accessible by admin users.",
    request_body=DiscountCodeSerializer,
    responses={200: DiscountCodeSerializer, 400: "Invalid data", 404: "Code not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def discount_code_update(request, pk):
    code = get_object_or_404(DiscountCode, pk=pk)
    serializer = DiscountCodeSerializer(code, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Discount code updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a discount code",
    operation_description="Deletes a discount code permanently. Only accessible by admin users.",
    responses={204: "Code deleted successfully", 404: "Code not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def discount_code_delete(request, pk):
    code = get_object_or_404(DiscountCode, pk=pk)
    code.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)

@swagger_auto_schema(
    method='get',
    operation_summary="List discount codes",
    operation_description="Returns all discount codes. Only accessible by admin users.",
    responses={200: DiscountCodeSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([IsAdminUser])
def discount_code_list(request):
    codes = DiscountCode.objects.all()
    serializer = DiscountCodeSerializer(codes, many=True)
    return Response({"data": serializer.data, "message": "Discount code list retrieved successfully"})

@swagger_auto_schema(
    method='post',
    operation_summary="Validate a discount code",
    operation_description=(
        "Validates a discount code for the authenticated user. "
        "Does not consume the code or apply it to a cart."
    ),
    request_body=DiscountCodeApplySerializer,
    responses={200: "Code is valid", 400: "Invalid code"}
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def discount_code_apply(request):
    serializer = DiscountCodeApplySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    code_value = serializer.validated_data['code']
    now = timezone.now()

    discount_code = DiscountCode.objects.filter(code=code_value).first()

    if not discount_code:
        return Response(
            {"error": "Discount code not found."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if discount_code.is_used:
        return Response(
            {"error": "This code has already been used."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not (discount_code.start_at <= now <= discount_code.end_at):
        return Response(
            {"error": "This code is expired or not yet valid."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if (
        discount_code.assigned_to_id is not None
        and discount_code.assigned_to_id != request.user.pk
    ):
        return Response(
            {"error": "This discount code is not assigned to your account."},
            status=status.HTTP_403_FORBIDDEN
        )

    return Response({
        "data": {
            "code": discount_code.code,
            "type": discount_code.type,
            "value": discount_code.value
        },
        "message": "Discount code is valid."
    }, status=status.HTTP_200_OK)

@swagger_auto_schema(
    method='get',
    operation_summary="List trending products",
    responses={200: ProductSerializer(many=True)}
)
@api_view(['GET'])
def trending_product_list(request):
    products = Product.objects.filter(
        is_active=True,
        is_trending=True,
        trending_is_active=True,
    ).order_by('trending_sort_order', 'id')

    serializer = ProductSerializer(
        products,
        many=True,
        context={'request': request}
    )

    return Response({
        "data": serializer.data,
        "message": "Trending products retrieved successfully"
    })