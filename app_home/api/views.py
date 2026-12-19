from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from app_home.models import (Banner ,HomeContent,SmallBanner,CompanyInformation, CompanyInformationContent,ContactPhone,)
from app_home.api.serializers import (BannerSerializer,HomeContentSerializer,SmallBannerSerializer,CompanyInformationSerializer, CompanyInformationUpdateSerializer,CompanyInformationContentSerializer ,ContactPhoneSerializer,)
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework.permissions  import IsAdminUser
from rest_framework import status
from django.shortcuts import get_object_or_404




@swagger_auto_schema(
    method='get',
    operation_summary="List active banners",
    operation_description="Returns all banners where status is active. This is a public endpoint, no login required.",
    responses={200: BannerSerializer(many=True)}
)
@api_view(['GET'])
def banner_list(request):
    banners = Banner.objects.filter(is_active=True)
    serializer = BannerSerializer(banners, many=True)
    return Response({"data": serializer.data, "message": "Banners retrieved successfully"})
    

@swagger_auto_schema(
    method='post',
    operation_summary="Create a new banner",
    operation_description="Creates a new banner. Only accessible by admin users.",
    request_body=BannerSerializer,
    responses={201: BannerSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def banner_create(request):
    serializer = BannerSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Banner created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='put',
    operation_summary="Update a banner",
    operation_description="Updates all fields of an existing banner. Only accessible by admin users.",
    request_body=BannerSerializer,
    responses={200: BannerSerializer, 400: "Invalid data", 404: "Banner not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def banner_update(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    serializer = BannerSerializer(banner, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Banner updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a banner",
    operation_description="Deletes a banner permanently. Only accessible by admin users.",
    responses={204: "Banner deleted successfully", 404: "Banner not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def banner_delete(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    banner.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)

@swagger_auto_schema(
    method='patch',
    operation_summary="Change banner status",
    operation_description="Activates or deactivates a banner. Only accessible by admin users.",
    responses={200: BannerSerializer, 404: "Banner not found"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def banner_change_status(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    banner.is_active = not banner.is_active
    banner.save()
    serializer = BannerSerializer(banner)
    return Response({"data": serializer.data, "message": "Banner status updated successfully"})

@swagger_auto_schema(
    method='patch',
    operation_summary="Change banners display order",
    operation_description="Updates the sort_order of multiple banners at once. Only accessible by admin users." ,
    responses={200: "Banners order updated successfully"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def banner_display_order(request):
    for item in request.data:
        Banner.objects.filter(id=item['id']).update(sort_order=item['sort_order'])
    return Response({"message": "Banners order updated successfully"})



@swagger_auto_schema(method='get', operation_summary="Get company main information",
    operation_description="Returns the company's main info: title, description, logo, status.",
    responses={200: CompanyInformationSerializer})
@api_view(['GET'])
def company_information_detail(request):
    company = CompanyInformation.objects.filter(is_active=True).first()
    if not company:
        return Response({"error": "Company information not set yet."}, status=status.HTTP_404_NOT_FOUND)
    serializer = CompanyInformationSerializer(company)
    return Response({"data": serializer.data, "message": "Company information retrieved successfully"})


@swagger_auto_schema(method='put', operation_summary="Update company main information",
    operation_description="Only accessible by admin users.",
    request_body=CompanyInformationUpdateSerializer,
    responses={200: CompanyInformationSerializer, 400: "Invalid data"})
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def company_information_update(request):
    company, _created = CompanyInformation.objects.get_or_create(id=1)

    serializer = CompanyInformationUpdateSerializer(
        company,
        data=request.data
    )

    if serializer.is_valid():
        company = serializer.save()
        return Response({
            "data": CompanyInformationSerializer(company).data,
            "message": "Company information updated successfully"
        })

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )

@swagger_auto_schema(method='get', operation_summary="List company text sections",
    operation_description="Returns text content sections ordered by sort_order.",
    responses={200: CompanyInformationContentSerializer(many=True)})
@api_view(['GET'])
def company_content_list(request):
    contents = CompanyInformationContent.objects.all().order_by('sort_order')
    serializer = CompanyInformationContentSerializer(contents, many=True)
    return Response({"data": serializer.data, "message": "Company content retrieved successfully"})


@swagger_auto_schema(method='get', operation_summary="Get a text section detail",
    responses={200: CompanyInformationContentSerializer, 404: "Not found"})
@api_view(['GET'])
def company_content_detail(request, pk):
    content = get_object_or_404(CompanyInformationContent, pk=pk)
    serializer = CompanyInformationContentSerializer(content)
    return Response({"data": serializer.data, "message": "Company content retrieved successfully"})


@swagger_auto_schema(method='post', operation_summary="Add a new text section",
    operation_description="Only accessible by admin users.",
    request_body=CompanyInformationContentSerializer,
    responses={201: CompanyInformationContentSerializer, 400: "Invalid data"})
@api_view(['POST'])
@permission_classes([IsAdminUser])
def company_content_create(request):
    company, _ = CompanyInformation.objects.get_or_create(id=1)
    serializer = CompanyInformationContentSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(company_information=company)
        return Response({"data": serializer.data, "message": "Company content created successfully"}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='put', operation_summary="Update a text section",
    operation_description="Only accessible by admin users.",
    request_body=CompanyInformationContentSerializer,
    responses={200: CompanyInformationContentSerializer, 400: "Invalid data", 404: "Not found"})
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def company_content_update(request, pk):
    content = get_object_or_404(CompanyInformationContent, pk=pk)
    serializer = CompanyInformationContentSerializer(content, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({"data": serializer.data, "message": "Company content updated successfully"})
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(method='delete', operation_summary="Delete a text section",
    operation_description="Only accessible by admin users.",
    responses={204: "Deleted successfully", 404: "Not found"})
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def company_content_delete(request, pk):
    content = get_object_or_404(CompanyInformationContent, pk=pk)
    content.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(method='patch', operation_summary="Reorder text sections",
    operation_description="Only accessible by admin users. Example body: [{\"id\": 1, \"sort_order\": 2}]",
    responses={200: "Order updated successfully"})
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def company_content_reorder(request):
    for item in request.data:
        CompanyInformationContent.objects.filter(id=item['id']).update(sort_order=item['sort_order'])
    return Response({"message": "Content order updated successfully"})




@swagger_auto_schema(
    method='get',
    operation_summary="Get home page structure",
    operation_description="Returns the full current structure of the home page (all sections, including banners, trending, discounts, categories, company info) ordered by sort_order. Only accessible by admin users.",
    responses={200: HomeContentSerializer(many=True)}
)
@api_view(['GET'])
@permission_classes([IsAdminUser])
def home_content_list(request):
    contents = HomeContent.objects.all().order_by('sort_order')
    serializer = HomeContentSerializer(contents, many=True)
    return Response({"data": serializer.data, "message": "Home contents retrieved successfully"})

@swagger_auto_schema(
    method='post',
    operation_summary="Create a home page section",
    operation_description="Creates a new home content section, linked to a banner, discount, or category depending on type. Only accessible by admin users.",
    request_body= HomeContentSerializer,
    responses={201: HomeContentSerializer, 400: "Invalid data"}
)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def home_content_create(request):
    serializer =  HomeContentSerializer(data=request.data)
    if serializer.is_valid():
        content = serializer.save()
        return Response(HomeContentSerializer(content).data, status=status.HTTP_201_CREATED)
    return Response({"data": HomeContentSerializer(content).data, "message": "Home content created successfully"}, status=status.HTTP_201_CREATED)


@swagger_auto_schema(
    method='put',
    operation_summary="Update a home page section",
    operation_description="Fully updates a home content section: title, sort_order, status, and the linked banner/discount/category id. Only accessible by admin users.",
    request_body= HomeContentSerializer,
    responses={200: HomeContentSerializer, 400: "Invalid data", 404: "Not found"}
)
@api_view(['PUT'])
@permission_classes([IsAdminUser])
def home_content_update(request, pk):
    content = get_object_or_404(HomeContent, pk=pk)
    serializer =  HomeContentSerializer(content, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(HomeContentSerializer(content).data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='delete',
    operation_summary="Delete a home page section",
    operation_description="Only accessible by admin users.",
    responses={204: "Deleted successfully", 404: "Not found"}
)
@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def home_content_delete(request, pk):
    content = get_object_or_404(HomeContent, pk=pk)
    content.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@swagger_auto_schema(
    method='patch',
    operation_summary="Reorder home page sections",
    operation_description="Updates sort_order of multiple home content sections. Only accessible by admin users. Example body: [{\"id\": 1, \"sort_order\": 2}]",
    responses={200: "Order updated successfully"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def home_content_reorder(request):
    for item in request.data:
        HomeContent.objects.filter(id=item['id']).update(sort_order=item['sort_order'])
    return Response({"message": "Home page order updated successfully"})


@swagger_auto_schema(
    method='patch',
    operation_summary="Change home section status",
    operation_description="Toggles active/inactive status of a home content section. Only accessible by admin users.",
    responses={200: HomeContentSerializer, 404: "Not found"}
)
@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def home_content_change_status(request, pk):
    content = get_object_or_404(HomeContent, pk=pk)
    content.is_active = not content.is_active
    content.save()
    return Response({"data": HomeContentSerializer(content).data, "message": "Home content status updated successfully"})


@swagger_auto_schema(
    method="get",
    operation_summary="List active contact phone numbers",
    operation_description=(
        "Returns all active contact phone numbers ordered by sort_order. "
        "This is a public endpoint and does not require authentication."
    ),
    responses={
        200: ContactPhoneSerializer(many=True),
    },
)
@api_view(["GET"])
def contact_phone_list(request):
    contact_phones = ContactPhone.objects.filter(
        is_active=True
    ).order_by("sort_order", "id")

    serializer = ContactPhoneSerializer(
        contact_phones,
        many=True,
    )

    return Response({
        "data": serializer.data,
        "message": "Contact phone numbers retrieved successfully",
    })



@swagger_auto_schema(
    method="get",
    operation_summary="Get the active small banner",
    responses={200: SmallBannerSerializer},
)
@api_view(["GET"])
def small_banner_list(request):
    banner = SmallBanner.objects.order_by("id").first()

    serializer = SmallBannerSerializer(
        banner,
        context={"request": request},
    )

    return Response({
        "data": serializer.data if banner else None,
        "message": "Small banner retrieved successfully",
    })

@swagger_auto_schema(
    method="post",
    operation_summary="Create a small banner",
    request_body=SmallBannerSerializer,
    responses={
        201: SmallBannerSerializer,
        400: "Invalid data",
    },
)
@api_view(["POST"])
@permission_classes([IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
def small_banner_create(request):
    if SmallBanner.objects.exists():
        return Response(
            {"message": "Only one small banner is allowed."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = SmallBannerSerializer(
        data=request.data,
        context={"request": request},
    )

    if serializer.is_valid():
        serializer.save()

        return Response({
            "data": serializer.data,
            "message": "Announcement created successfully",
        }, status=status.HTTP_201_CREATED)

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST,
    )

@swagger_auto_schema(
    method="put",
    operation_summary="Update a small banner",
    request_body=SmallBannerSerializer,
    responses={
        200: SmallBannerSerializer,
        400: "Invalid data",
        404: "Not found",
    },
)
@swagger_auto_schema(
    method="patch",
    operation_summary="Partially update a small banner",
    request_body=SmallBannerSerializer,
    responses={
        200: SmallBannerSerializer,
        400: "Invalid data",
        404: "Not found",
    },
)
@api_view(["PUT", "PATCH"])
@permission_classes([IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
def small_banner_update(request, pk):
    banner = get_object_or_404(SmallBanner, pk=pk)

    serializer = SmallBannerSerializer(
        banner,
        data=request.data,
        partial=(request.method == "PATCH"),
        context={"request": request},
    )

    if serializer.is_valid():
        serializer.save()

        return Response({
            "data": serializer.data,
            "message": "Announcement updated successfully",
        })

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST,
    )
@swagger_auto_schema(
    method="delete",
    operation_summary="Delete a small banner",
    responses={
        204: "Deleted successfully",
        404: "Not found",
    },
)
@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def small_banner_delete(request, pk):
    banner = get_object_or_404(SmallBanner, pk=pk)
    banner.delete()

    return Response(
        status=status.HTTP_204_NO_CONTENT
    )