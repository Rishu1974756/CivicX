class NotificationItem {
  final String id;
  final String complaintId;
  final String title;
  final String message;
  final String category;
  final bool read;
  final String createdAt;

  const NotificationItem({
    required this.id,
    required this.complaintId,
    required this.title,
    required this.message,
    required this.category,
    required this.read,
    required this.createdAt,
  });

  factory NotificationItem.fromJson(Map<String, dynamic> json) {
    return NotificationItem(
      id: (json['id'] ?? json['notification_id'] ?? '').toString(),
      complaintId: (json['complaint_id'] ?? '').toString(),
      title: (json['title'] ?? 'Update').toString(),
      message: (json['message'] ?? '').toString(),
      category: (json['category'] ?? 'status_update').toString(),
      read: json['read'] == true,
      createdAt: (json['created_at'] ?? '').toString(),
    );
  }
}
