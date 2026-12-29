import '../core/format.dart';

class PhoneNumber {
  PhoneNumber({
    required this.id,
    required this.phone,
    required this.network,
    required this.networkLabel,
    required this.isPrimary,
    required this.verified,
  });

  final int id;
  final String phone;
  final String network;
  final String networkLabel;
  final bool isPrimary;
  final bool verified;

  factory PhoneNumber.fromJson(Map<String, dynamic> json) => PhoneNumber(
        id: json['id'] as int,
        phone: json['phone'] as String,
        network: json['network'] as String,
        networkLabel: json['network_label'] as String? ?? '',
        isPrimary: json['is_primary'] == true,
        verified: json['verified'] == true,
      );
}

class UserAccount {
  UserAccount({
    required this.id,
    required this.name,
    required this.phone,
    required this.status,
    required this.createdAt,
    required this.numbers,
    this.transactionCount,
    this.isVip = false,
    this.isDelivery = false,
  });

  final int id;
  final String name;
  final String phone;
  final String status;
  final String createdAt;
  final List<PhoneNumber> numbers;
  final int? transactionCount;
  final bool isVip;
  final bool isDelivery;

  PhoneNumber? get primary {
    for (final number in numbers) {
      if (number.isPrimary && number.verified) return number;
    }
    if (numbers.isEmpty) return null;
    return numbers.first;
  }

  factory UserAccount.fromJson(Map<String, dynamic> json) => UserAccount(
        id: json['id'] as int,
        name: json['name'] as String,
        phone: json['phone'] as String,
        status: json['status'] as String? ?? 'active',
        createdAt: json['created_at'] as String? ?? '',
        transactionCount: json['transaction_count'] as int?,
        isVip: json['is_vip'] == true,
        isDelivery: json['is_delivery'] == true,
        numbers: ((json['numbers'] as List?) ?? []).map((item) => PhoneNumber.fromJson(item as Map<String, dynamic>)).toList(),
      );
}

class PdrPoint {
  PdrPoint({
    required this.id,
    required this.code,
    required this.name,
    required this.managerName,
    required this.phone,
    required this.address,
    required this.commune,
    required this.city,
    required this.lat,
    required this.lng,
    required this.usdDeclared,
    required this.cdfDeclared,
    required this.usdReserved,
    required this.cdfReserved,
    required this.usdAvailable,
    required this.cdfAvailable,
    required this.acceptsDeposits,
    required this.networks,
    required this.networkLabels,
    required this.status,
    required this.isOpen,
    required this.ratingAvg,
    required this.ratingCount,
    required this.openingHours,
    this.distanceM,
    this.etaMin,
    this.availableForRequest,
    this.daySuccessVolumeCdf = 0,
    this.liquidityCoverCdf = 0,
    this.liquidityCoverPercent = 0,
    this.canToggleOpen,
    this.mustChangePassword = false,
  });

  final int id;
  final String code;
  final String name;
  final String managerName;
  final String phone;
  final String address;
  final String commune;
  final String city;
  final double lat;
  final double lng;
  final double usdDeclared;
  final double cdfDeclared;
  final double usdReserved;
  final double cdfReserved;
  final double usdAvailable;
  final double cdfAvailable;
  final bool acceptsDeposits;
  final List<String> networks;
  final List<String> networkLabels;
  final String status;
  final bool isOpen;
  final double ratingAvg;
  final int ratingCount;
  final String openingHours;
  final double? distanceM;
  final int? etaMin;
  final bool? availableForRequest;
  final double daySuccessVolumeCdf;
  final double liquidityCoverCdf;
  final double liquidityCoverPercent;
  final bool? canToggleOpen;
  final bool mustChangePassword;

  /// Peut ouvrir/fermer si solde CDF > seuil minimum défini en paramètres.
  bool get hasAvailableLiquidity => canToggleOpen ?? (cdfAvailable > liquidityCoverCdf);

  PdrPoint copyWith({bool? mustChangePassword, bool? isOpen, double? cdfAvailable, double? cdfDeclared}) => PdrPoint(
        id: id,
        code: code,
        name: name,
        managerName: managerName,
        phone: phone,
        address: address,
        commune: commune,
        city: city,
        lat: lat,
        lng: lng,
        usdDeclared: usdDeclared,
        cdfDeclared: cdfDeclared ?? this.cdfDeclared,
        usdReserved: usdReserved,
        cdfReserved: cdfReserved,
        usdAvailable: usdAvailable,
        cdfAvailable: cdfAvailable ?? this.cdfAvailable,
        acceptsDeposits: acceptsDeposits,
        networks: networks,
        networkLabels: networkLabels,
        status: status,
        isOpen: isOpen ?? this.isOpen,
        ratingAvg: ratingAvg,
        ratingCount: ratingCount,
        openingHours: openingHours,
        distanceM: distanceM,
        etaMin: etaMin,
        availableForRequest: availableForRequest,
        daySuccessVolumeCdf: daySuccessVolumeCdf,
        liquidityCoverCdf: liquidityCoverCdf,
        liquidityCoverPercent: liquidityCoverPercent,
        canToggleOpen: canToggleOpen,
        mustChangePassword: mustChangePassword ?? this.mustChangePassword,
      );

  factory PdrPoint.fromJson(Map<String, dynamic> json) => PdrPoint(
        id: json['id'] as int,
        code: json['code'] as String,
        name: json['name'] as String,
        managerName: json['manager_name'] as String? ?? '',
        phone: json['phone'] as String? ?? '',
        address: json['address'] as String? ?? '',
        commune: json['commune'] as String? ?? '',
        city: json['city'] as String? ?? 'Kinshasa',
        lat: (json['lat'] as num).toDouble(),
        lng: (json['lng'] as num).toDouble(),
        usdDeclared: (json['usd_declared'] as num?)?.toDouble() ?? 0,
        cdfDeclared: (json['cdf_declared'] as num?)?.toDouble() ?? 0,
        usdReserved: (json['usd_reserved'] as num?)?.toDouble() ?? 0,
        cdfReserved: (json['cdf_reserved'] as num?)?.toDouble() ?? 0,
        usdAvailable: (json['usd_available'] as num?)?.toDouble() ?? 0,
        cdfAvailable: (json['cdf_available'] as num?)?.toDouble() ?? 0,
        acceptsDeposits: json['accepts_deposits'] == true,
        networks: ((json['networks'] as List?) ?? []).map((item) => item.toString()).toList(),
        networkLabels: ((json['network_labels'] as List?) ?? []).map((item) => item.toString()).toList(),
        status: json['status'] as String? ?? 'active',
        isOpen: json['is_open'] == true,
        ratingAvg: (json['rating_avg'] as num?)?.toDouble() ?? 0,
        ratingCount: json['rating_count'] as int? ?? 0,
        openingHours: json['opening_hours'] as String? ?? '',
        distanceM: (json['distance_m'] as num?)?.toDouble(),
        etaMin: json['eta_min'] as int?,
        availableForRequest: json['available_for_request'] as bool?,
        daySuccessVolumeCdf: (json['day_success_volume_cdf'] as num?)?.toDouble() ?? 0,
        liquidityCoverCdf: (json['liquidity_cover_cdf'] as num?)?.toDouble() ?? 0,
        liquidityCoverPercent: (json['liquidity_cover_percent'] as num?)?.toDouble() ?? 0,
        canToggleOpen: json['can_toggle_open'] as bool?,
        mustChangePassword: json['must_change_password'] == true,
      );
}

class TimelineEvent {
  TimelineEvent({required this.status, required this.label, required this.createdAt});
  final String status;
  final String label;
  final String createdAt;

  factory TimelineEvent.fromJson(Map<String, dynamic> json) => TimelineEvent(
        status: json['status'] as String? ?? '',
        label: shopCopy(json['label'] as String? ?? ''),
        createdAt: json['created_at'] as String? ?? '',
      );
}

class CashOperation {
  CashOperation({
    required this.id,
    required this.reference,
    required this.type,
    required this.userId,
    required this.userName,
    required this.pdrId,
    required this.pdrName,
    required this.pdrAddress,
    required this.pdrCommune,
    required this.pdrLat,
    required this.pdrLng,
    required this.pdrHours,
    required this.pdrPhone,
    required this.phone,
    required this.network,
    required this.networkLabel,
    required this.amount,
    required this.currency,
    required this.fees,
    required this.total,
    required this.status,
    required this.tokenCode,
    required this.tokenStatus,
    required this.tokenExpiresAt,
    required this.ratingStars,
    required this.ratingComment,
    required this.createdAt,
    required this.timeline,
  });

  final int id;
  final String reference;
  final String type;
  final int userId;
  final String userName;
  final int pdrId;
  final String pdrName;
  final String pdrAddress;
  final String pdrCommune;
  final double pdrLat;
  final double pdrLng;
  final String pdrHours;
  final String pdrPhone;
  final String phone;
  final String network;
  final String networkLabel;
  final double amount;
  final String currency;
  final double fees;
  final double total;
  final String status;
  final String? tokenCode;
  final String? tokenStatus;
  final String? tokenExpiresAt;
  final int? ratingStars;
  final String? ratingComment;
  final String createdAt;
  final List<TimelineEvent> timeline;

  bool get isWithdrawal => type == 'withdrawal';

  Map<String, dynamic> toJson() => {
        'id': id,
        'reference': reference,
        'type': type,
        'user_id': userId,
        'user_name': userName,
        'pdr_id': pdrId,
        'pdr_name': pdrName,
        'pdr_address': pdrAddress,
        'pdr_commune': pdrCommune,
        'pdr_lat': pdrLat,
        'pdr_lng': pdrLng,
        'pdr_hours': pdrHours,
        'pdr_phone': pdrPhone,
        'phone': phone,
        'network': network,
        'network_label': networkLabel,
        'amount': amount,
        'currency': currency,
        'fees': fees,
        'total': total,
        'status': status,
        'token_code': tokenCode,
        'token_status': tokenStatus,
        'token_expires_at': tokenExpiresAt,
        'rating_stars': ratingStars,
        'rating_comment': ratingComment,
        'created_at': createdAt,
        'timeline': timeline
            .map((event) => {'status': event.status, 'label': event.label, 'created_at': event.createdAt})
            .toList(),
      };

  factory CashOperation.fromJson(Map<String, dynamic> json) => CashOperation(
        id: json['id'] as int,
        reference: json['reference'] as String,
        type: json['type'] as String,
        userId: json['user_id'] as int,
        userName: json['user_name'] as String? ?? '',
        pdrId: json['pdr_id'] as int,
        pdrName: json['pdr_name'] as String? ?? '',
        pdrAddress: json['pdr_address'] as String? ?? '',
        pdrCommune: json['pdr_commune'] as String? ?? '',
        pdrLat: (json['pdr_lat'] as num?)?.toDouble() ?? 0,
        pdrLng: (json['pdr_lng'] as num?)?.toDouble() ?? 0,
        pdrHours: json['pdr_hours'] as String? ?? '',
        pdrPhone: json['pdr_phone'] as String? ?? '',
        phone: json['phone'] as String? ?? '',
        network: json['network'] as String? ?? '',
        networkLabel: json['network_label'] as String? ?? '',
        amount: (json['amount'] as num?)?.toDouble() ?? 0,
        currency: json['currency'] as String? ?? 'USD',
        fees: (json['fees'] as num?)?.toDouble() ?? 0,
        total: (json['total'] as num?)?.toDouble() ?? 0,
        status: json['status'] as String? ?? '',
        tokenCode: json['token_code'] as String?,
        tokenStatus: json['token_status'] as String?,
        tokenExpiresAt: json['token_expires_at'] as String?,
        ratingStars: json['rating_stars'] as int?,
        ratingComment: json['rating_comment'] as String?,
        createdAt: json['created_at'] as String? ?? '',
        timeline: ((json['timeline'] as List?) ?? []).map((item) => TimelineEvent.fromJson(item as Map<String, dynamic>)).toList(),
      );
}

class AppNotification {
  AppNotification({
    required this.id,
    required this.title,
    required this.body,
    required this.isRead,
    required this.createdAt,
    this.operationId,
  });

  final int id;
  final String title;
  final String body;
  final bool isRead;
  final String createdAt;
  final int? operationId;

  factory AppNotification.fromJson(Map<String, dynamic> json) => AppNotification(
        id: json['id'] as int,
        title: shopCopy(json['title'] as String? ?? ''),
        body: shopCopy(json['body'] as String? ?? ''),
        isRead: json['is_read'] == true,
        createdAt: json['created_at'] as String? ?? '',
        operationId: json['operation_id'] as int?,
      );
}

class RatingItem {
  RatingItem({
    required this.id,
    required this.userName,
    required this.stars,
    required this.comment,
    required this.createdAt,
    this.pdrName,
  });

  final int id;
  final String userName;
  final int stars;
  final String comment;
  final String createdAt;
  final String? pdrName;

  factory RatingItem.fromJson(Map<String, dynamic> json) => RatingItem(
        id: json['id'] as int,
        userName: json['user_name'] as String? ?? '',
        stars: json['stars'] as int? ?? 0,
        comment: json['comment'] as String? ?? '',
        createdAt: json['created_at'] as String? ?? '',
        pdrName: json['pdr_name'] as String?,
      );
}

class AppSettings {
  AppSettings({
    required this.pdrMinBalanceCdf,
    required this.tokenMinutes,
    required this.usdCdfRate,
    required this.searchRadiusM,
    required this.pdrOfferSeconds,
    required this.clientServiceFeeUsd,
    required this.clientServiceFeeCdf,
    required this.vipServiceFeeUsd,
    required this.vipServiceFeeCdf,
    required this.vipMinWithdrawalUsd,
    required this.vipMinWithdrawalCdf,
    required this.serviceWithdrawalUsd,
    required this.serviceWithdrawalCdf,
    required this.serviceDepositUsd,
    required this.serviceDepositCdf,
    required this.serviceVipWithdrawalUsd,
    required this.serviceVipWithdrawalCdf,
    required this.serviceVipDepositUsd,
    required this.serviceVipDepositCdf,
    required this.banner,
    required this.appVersion,
    required this.appMinVersion,
    required this.appDownloadUrl,
    required this.appUpdateMessage,
  });

  final double pdrMinBalanceCdf;
  final int tokenMinutes;
  final double usdCdfRate;
  final int searchRadiusM;
  final int pdrOfferSeconds;
  final double clientServiceFeeUsd;
  final double clientServiceFeeCdf;
  final double vipServiceFeeUsd;
  final double vipServiceFeeCdf;
  final double vipMinWithdrawalUsd;
  final double vipMinWithdrawalCdf;
  final bool serviceWithdrawalUsd;
  final bool serviceWithdrawalCdf;
  final bool serviceDepositUsd;
  final bool serviceDepositCdf;
  final bool serviceVipWithdrawalUsd;
  final bool serviceVipWithdrawalCdf;
  final bool serviceVipDepositUsd;
  final bool serviceVipDepositCdf;
  final String banner;
  final String appVersion;
  final String appMinVersion;
  final String appDownloadUrl;
  final String appUpdateMessage;

  static final fallback = AppSettings(
    pdrMinBalanceCdf: 50000,
    tokenMinutes: 30,
    usdCdfRate: 2880,
    searchRadiusM: 1000,
    pdrOfferSeconds: 30,
    clientServiceFeeUsd: 1,
    clientServiceFeeCdf: 2000,
    vipServiceFeeUsd: 1,
    vipServiceFeeCdf: 2000,
    vipMinWithdrawalUsd: 500,
    vipMinWithdrawalCdf: 1440000,
    serviceWithdrawalUsd: true,
    serviceWithdrawalCdf: true,
    serviceDepositUsd: true,
    serviceDepositCdf: true,
    serviceVipWithdrawalUsd: true,
    serviceVipWithdrawalCdf: true,
    serviceVipDepositUsd: true,
    serviceVipDepositCdf: true,
    banner: '',
    appVersion: '1.0.0',
    appMinVersion: '1.0.0',
    appDownloadUrl: '',
    appUpdateMessage: 'Une nouvelle version de Fast-Cash est disponible. Téléchargez-la pour continuer.',
  );

  factory AppSettings.fromJson(Map<String, dynamic> json) => AppSettings(
        pdrMinBalanceCdf: (json['pdr_min_balance_cdf'] as num?)?.toDouble() ?? 50000,
        tokenMinutes: json['token_minutes'] as int? ?? 30,
        usdCdfRate: (json['usd_cdf_rate'] as num?)?.toDouble() ?? 2880,
        searchRadiusM: (json['search_radius_m'] as num?)?.toInt() ?? 1000,
        pdrOfferSeconds: ((json['pdr_offer_seconds'] as num?)?.toInt() ?? 30).clamp(5, 120),
        clientServiceFeeUsd: (json['client_service_fee_usd'] as num?)?.toDouble() ?? 1,
        clientServiceFeeCdf: (json['client_service_fee_cdf'] as num?)?.toDouble() ?? 2000,
        vipServiceFeeUsd: (json['vip_service_fee_usd'] as num?)?.toDouble() ?? 1,
        vipServiceFeeCdf: (json['vip_service_fee_cdf'] as num?)?.toDouble() ?? 2000,
        vipMinWithdrawalUsd: (json['vip_min_withdrawal_usd'] as num?)?.toDouble() ?? 500,
        vipMinWithdrawalCdf: (json['vip_min_withdrawal_cdf'] as num?)?.toDouble() ??
            (((json['vip_min_withdrawal_usd'] as num?)?.toDouble() ?? 500) * ((json['usd_cdf_rate'] as num?)?.toDouble() ?? 2880)),
        serviceWithdrawalUsd: json['service_withdrawal_usd'] != false,
        serviceWithdrawalCdf: json['service_withdrawal_cdf'] != false,
        serviceDepositUsd: json['service_deposit_usd'] != false,
        serviceDepositCdf: json['service_deposit_cdf'] != false,
        serviceVipWithdrawalUsd: json['service_vip_withdrawal_usd'] != false,
        serviceVipWithdrawalCdf: json['service_vip_withdrawal_cdf'] != false,
        serviceVipDepositUsd: json['service_vip_deposit_usd'] != false,
        serviceVipDepositCdf: json['service_vip_deposit_cdf'] != false,
        banner: json['banner'] as String? ?? '',
        appVersion: json['app_version'] as String? ?? '1.0.0',
        appMinVersion: json['app_min_version'] as String? ?? '1.0.0',
        appDownloadUrl: json['app_download_url'] as String? ?? '',
        appUpdateMessage: json['app_update_message'] as String? ??
            'Une nouvelle version de Fast-Cash est disponible. Téléchargez-la pour continuer.',
      );

  double clientServiceFee(String currency) {
    if (currency != 'USD') return clientServiceFeeCdf;
    final rate = usdCdfRate > 0 ? usdCdfRate : 2880;
    return double.parse((clientServiceFeeCdf / rate).toStringAsFixed(2));
  }

  double vipServiceFee(String currency) {
    if (currency != 'USD') return vipServiceFeeCdf;
    final rate = usdCdfRate > 0 ? usdCdfRate : 2880;
    return double.parse((vipServiceFeeCdf / rate).toStringAsFixed(2));
  }

  double vipMinWithdrawal(String currency) {
    if (currency == 'USD') return vipMinWithdrawalUsd;
    final rate = usdCdfRate > 0 ? usdCdfRate : 2880;
    return vipMinWithdrawalCdf > 0 ? vipMinWithdrawalCdf : vipMinWithdrawalUsd * rate;
  }

  bool serviceEnabled({required bool vip, required String type, required String currency}) {
    final withdrawal = type == 'withdrawal';
    if (vip) {
      if (withdrawal) return currency == 'USD' ? serviceVipWithdrawalUsd : serviceVipWithdrawalCdf;
      return currency == 'USD' ? serviceVipDepositUsd : serviceVipDepositCdf;
    }
    if (withdrawal) return currency == 'USD' ? serviceWithdrawalUsd : serviceWithdrawalCdf;
    return currency == 'USD' ? serviceDepositUsd : serviceDepositCdf;
  }

  bool anyServiceEnabled({required bool vip, required String type}) {
    return serviceEnabled(vip: vip, type: type, currency: 'USD') || serviceEnabled(vip: vip, type: type, currency: 'CDF');
  }

  String unavailableServiceMessage({required bool vip, required String type, String? currency}) {
    final action = type == 'withdrawal' ? 'retrait' : 'dépôt';
    final vipLabel = vip ? ' VIP' : '';
    if (currency == null || currency.isEmpty) {
      return 'Le $action$vipLabel est indisponible pour le moment.';
    }
    return 'Le $action$vipLabel $currency est indisponible pour le moment.';
  }
}

class CarouselSlide {
  CarouselSlide({
    required this.id,
    required this.audience,
    required this.title,
    required this.body,
    required this.imageData,
    required this.sortOrder,
    required this.isActive,
  });

  final int id;
  final String audience;
  final String title;
  final String body;
  final String imageData;
  final int sortOrder;
  final bool isActive;

  factory CarouselSlide.fromJson(Map<String, dynamic> json) => CarouselSlide(
        id: json['id'] as int? ?? 0,
        audience: json['audience'] as String? ?? 'user',
        title: shopCopy(json['title'] as String? ?? ''),
        body: shopCopy(json['body'] as String? ?? ''),
        imageData: json['image_data'] as String? ?? '',
        sortOrder: json['sort_order'] as int? ?? 0,
        isActive: json['is_active'] != false,
      );
}

class SoldeCutItem {
  SoldeCutItem({
    required this.id,
    required this.reference,
    required this.type,
    required this.status,
    required this.amount,
    required this.currency,
    required this.amountCdf,
    required this.cutCdf,
    required this.network,
    required this.networkLabel,
    required this.userName,
    required this.createdAt,
    required this.updatedAt,
  });

  final int id;
  final String reference;
  final String type;
  final String status;
  final double amount;
  final String currency;
  final double amountCdf;
  final double cutCdf;
  final String network;
  final String networkLabel;
  final String userName;
  final String createdAt;
  final String updatedAt;

  bool get isWithdrawal => type == 'withdrawal';

  factory SoldeCutItem.fromJson(Map<String, dynamic> json) => SoldeCutItem(
        id: json['id'] as int,
        reference: json['reference'] as String? ?? '',
        type: json['type'] as String? ?? 'withdrawal',
        status: json['status'] as String? ?? '',
        amount: (json['amount'] as num?)?.toDouble() ?? 0,
        currency: json['currency'] as String? ?? 'CDF',
        amountCdf: (json['amount_cdf'] as num?)?.toDouble() ?? 0,
        cutCdf: (json['cut_cdf'] as num?)?.toDouble() ?? 0,
        network: json['network'] as String? ?? '',
        networkLabel: json['network_label'] as String? ?? '',
        userName: json['user_name'] as String? ?? '',
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

class SearchResult {
  SearchResult({required this.radiusM, required this.simulated, required this.lat, required this.lng, required this.results});
  final int radiusM;
  final bool simulated;
  final double lat;
  final double lng;
  final List<PdrPoint> results;

  factory SearchResult.fromJson(Map<String, dynamic> json) {
    final origin = json['origin'] as Map<String, dynamic>? ?? {};
    return SearchResult(
      radiusM: json['radius_m'] as int? ?? 0,
      simulated: origin['simulated'] == true,
      lat: (origin['lat'] as num?)?.toDouble() ?? -4.3038,
      lng: (origin['lng'] as num?)?.toDouble() ?? 15.3005,
      results: ((json['results'] as List?) ?? []).map((item) => PdrPoint.fromJson(item as Map<String, dynamic>)).toList(),
    );
  }
}

class VipOperation {
  VipOperation({
    required this.id,
    required this.reference,
    required this.type,
    required this.userId,
    required this.userName,
    required this.phone,
    required this.network,
    required this.networkLabel,
    required this.amount,
    required this.currency,
    required this.status,
    required this.deliveryUserId,
    required this.deliveryName,
    required this.tokenCode,
    required this.ratingStars,
    required this.createdAt,
    this.ratingComment = '',
    this.serviceFee = 0,
    this.companyPhone = '',
    this.companyName = '',
    this.locationRef = '',
    this.lat,
    this.lng,
  });

  final int id;
  final String reference;
  final String type;
  final int userId;
  final String userName;
  final String phone;
  final String network;
  final String networkLabel;
  final double amount;
  final String currency;
  final String status;
  final int? deliveryUserId;
  final String deliveryName;
  final String? tokenCode;
  final int? ratingStars;
  final String createdAt;
  final String ratingComment;
  final double serviceFee;
  final String companyPhone;
  final String companyName;
  final String locationRef;
  final double? lat;
  final double? lng;

  bool get isWithdrawal => type == 'withdrawal';
  bool get canShowTicket {
    if ((tokenCode ?? '').isEmpty) return false;
    if (!isWithdrawal) return true;
    return status == 'delivering' || status == 'completed' || status == 'user_confirmed';
  }

  bool get isDepositCollecting =>
      !isWithdrawal && (status == 'receiver_assigned' || status == 'delivering');

  factory VipOperation.fromJson(Map<String, dynamic> json) => VipOperation(
        id: json['id'] as int? ?? 0,
        reference: json['reference'] as String? ?? '',
        type: json['type'] as String? ?? 'withdrawal',
        userId: json['user_id'] as int? ?? 0,
        userName: json['user_name'] as String? ?? '',
        phone: json['phone'] as String? ?? '',
        network: json['network'] as String? ?? '',
        networkLabel: json['network_label'] as String? ?? '',
        amount: (json['amount'] as num?)?.toDouble() ?? 0,
        currency: json['currency'] as String? ?? 'CDF',
        status: json['status'] as String? ?? '',
        deliveryUserId: json['delivery_user_id'] as int?,
        deliveryName: json['delivery_name'] as String? ?? '',
        tokenCode: json['token_code'] as String?,
        ratingStars: json['rating_stars'] as int?,
        createdAt: json['created_at'] as String? ?? '',
        ratingComment: json['rating_comment'] as String? ?? '',
        serviceFee: (json['service_fee'] as num?)?.toDouble() ?? 0,
        companyPhone: json['company_phone'] as String? ?? '',
        companyName: json['company_name'] as String? ?? '',
        locationRef: json['location_ref'] as String? ?? '',
        lat: (json['lat'] as num?)?.toDouble(),
        lng: (json['lng'] as num?)?.toDouble(),
      );
}
