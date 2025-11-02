from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Prefetch, Count, Q
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.utils import timezone

# Import Models
from .models import Task, Attendance, TaskSubmission, Grade 

# Import Serializers (Pastikan GradeSubmissionSerializer sudah ada di serializers.py)
from .serializers import (
    TaskSerializer, 
    AttendanceSerializer, 
    TaskSubmissionSerializer, 
    GradeSubmissionSerializer, 
    GradeSerializer,
    UserSerializer
)

User = get_user_model()

# --- Custom Permissions ---
class IsTeacherOrAdmin(permissions.BasePermission):
    """Memastikan hanya Guru/Admin (superuser) yang dapat mengakses."""
    def has_permission(self, request, view):
        # Izin untuk semua metode jika user adalah superuser (Guru/Admin)
        return request.user.is_authenticated and request.user.is_superuser

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Izin kustom untuk mengizinkan pemilik objek dapat mengedit, 
    selain itu hanya baca. Digunakan untuk TaskSubmission.
    """
    def has_object_permission(self, request, view, obj):
        # Baca izin diberikan untuk setiap permintaan.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Izin tulis hanya diberikan kepada pemilik (siswa yang mengirimkan).
        return obj.siswa == request.user

# --- TASK VIEWSET ---
class TaskViewSet(viewsets.ModelViewSet):
    """
    Menyediakan operasi CRUD untuk Tugas (Task).
    Guru: CRUD. Siswa: R (hanya tugas yang relevan).
    """
    serializer_class = TaskSerializer
    
    def get_permissions(self):
        """Menetapkan izin berdasarkan aksi."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            self.permission_classes = [IsTeacherOrAdmin]
        else:
            self.permission_classes = [permissions.IsAuthenticated]
        return super().get_permissions()

    def get_queryset(self):
        """Filter queryset berdasarkan peran pengguna."""
        user = self.request.user
        if user.is_superuser:
            # Guru/Admin melihat semua tugas
            return Task.objects.all().select_related('guru').order_by('-batas_waktu')
        else:
            # Siswa hanya melihat tugas yang relevan (semua tugas aktif saat ini)
            return Task.objects.filter(batas_waktu__gte=timezone.now()).select_related('guru').order_by('-batas_waktu')

    def perform_create(self, serializer):
        """Secara otomatis menetapkan guru yang membuat tugas."""
        # Menetapkan user yang sedang login sebagai guru (hanya berlaku jika user adalah superuser)
        serializer.save(guru=self.request.user)

    @action(detail=False, methods=['get'], url_path='rekap-nilai')
    def rekap_nilai_tugas(self, request):
        """
        Menghasilkan rekap nilai tugas untuk frontend (berbeda format untuk Guru dan Siswa).
        """
        user = request.user
        is_guru = user.is_superuser
        
        # Prefetch semua kiriman dan nilai yang terkait untuk meminimalisir query database
        tasks = self.get_queryset().prefetch_related(
            Prefetch(
                'kiriman', 
                queryset=TaskSubmission.objects.select_related('siswa', 'grade')
            )
        )
        
        task_list = []
        
        # Jika Guru, ambil semua siswa untuk perbandingan (siswa yang bukan superuser)
        all_students = User.objects.filter(is_superuser=False).values('id', 'username')
        all_student_map = {s['id']: s['username'] for s in all_students}

        for task in tasks:
            siswa_submissions_map = {}
            
            # 1. Isi data dari submission yang sudah ada
            for submission in task.kiriman.all():
                nilai_obj = getattr(submission, 'grade', None)
                
                siswa_data = {
                    'siswa_id': submission.siswa.id,
                    'siswa_username': submission.siswa.username,
                    'status_pengumpulan': 'Sudah Dikumpulkan',
                    'tanggal_pengiriman': submission.tanggal_pengiriman.isoformat() if submission.tanggal_pengiriman else '-',
                    'nilai': nilai_obj.nilai if nilai_obj else 'Belum Dinilai',
                    'komentar': nilai_obj.komentar_guru if nilai_obj else '-',
                    'submission_id': submission.id # Penting untuk koneksi penilaian
                }
                siswa_submissions_map[submission.siswa.id] = siswa_data

            final_submissions = []

            if is_guru:
                # 2. Jika Guru, tambahkan siswa yang belum mengumpulkan
                for student_id, student_username in all_student_map.items():
                    if student_id not in siswa_submissions_map:
                        siswa_submissions_map[student_id] = {
                            'siswa_id': student_id,
                            'siswa_username': student_username,
                            'status_pengumpulan': 'Belum Dikumpulkan',
                            'tanggal_pengiriman': '-',
                            'nilai': 'Belum Dinilai',
                            'komentar': '-',
                            'submission_id': None
                        }
                # Guru melihat semua siswa (diurutkan berdasarkan username)
                final_submissions = sorted(list(siswa_submissions_map.values()), key=lambda x: x['siswa_username'])
            else:
                # 3. Jika Siswa, hanya tampilkan data dirinya sendiri
                if user.id in siswa_submissions_map:
                    final_submissions.append(siswa_submissions_map[user.id])
                else:
                    # Jika siswa belum mengumpulkan
                    final_submissions.append({
                        'siswa_id': user.id,
                        'siswa_username': user.username,
                        'status_pengumpulan': 'Belum Dikumpulkan',
                        'tanggal_pengiriman': '-',
                        'nilai': 'Belum Dinilai',
                        'komentar': '-',
                        'submission_id': None
                    })

            task_list.append({
                'id': task.id,
                'judul': task.judul,
                'mata_pelajaran': task.mata_pelajaran,
                'batas_waktu': task.batas_waktu.isoformat() if task.batas_waktu else '-',
                'hasil_siswa': final_submissions,
            })
            
        return Response(task_list)

# --- TASK SUBMISSION VIEWSET ---
class TaskSubmissionViewSet(viewsets.ModelViewSet):
    """Menyediakan operasi CRUD untuk TaskSubmission."""
    serializer_class = TaskSubmissionSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]

    def get_queryset(self):
        """Filter submission: Guru melihat semua, Siswa hanya melihat miliknya."""
        user = self.request.user
        queryset = TaskSubmission.objects.all().select_related('siswa', 'tugas__guru', 'grade')
        
        if user.is_superuser:
            # Guru/Admin melihat semua
            return queryset.order_by('-tanggal_pengiriman')
        else:
            # Siswa hanya melihat submission miliknya
            return queryset.filter(siswa=user).order_by('-tanggal_pengiriman')

    def perform_create(self, serializer):
        """Secara otomatis menetapkan siswa dan tanggal pengiriman."""
        # Siswa diisi otomatis di serializer.create()
        # Tanggal pengiriman diisi otomatis di models.py
        serializer.save(siswa=self.request.user)

    # Catatan: Update/Delete submission harus dihandle oleh IsOwnerOrReadOnly.

# --- GRADE VIEWSET (Memperbaiki ImportError) ---
class GradeViewSet(viewsets.ViewSet):
    """
    Endpoint untuk menerima dan menyimpan nilai tugas siswa (khusus Guru/Admin).
    Merespons ke POST /api/penilaian/
    """
    permission_classes = [IsTeacherOrAdmin]
    serializer_class = GradeSubmissionSerializer # Diperlukan untuk dokumentasi dan validasi

    def create(self, request):
        """Menerima data penilaian dan menyimpan/memperbarui Grade."""
        serializer = GradeSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        task_id = serializer.validated_data['task_id']
        siswa_id = serializer.validated_data['siswa_id']
        nilai = serializer.validated_data['nilai']
        komentar = serializer.validated_data.get('komentar_guru', '')

        # 1. Cari TaskSubmission yang sesuai
        try:
            # Tugas submission harus ada sebelum bisa dinilai
            submission = TaskSubmission.objects.get(
                tugas_id=task_id, 
                siswa_id=siswa_id
            )
        except TaskSubmission.DoesNotExist:
            return Response(
                {"detail": "Pengiriman tugas tidak ditemukan. Siswa mungkin belum mengumpulkan."},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Cek apakah penilaian sudah ada (relasi one-to-one 'grade') atau buat yang baru
        grade_instance, created = Grade.objects.get_or_create(
            tugas_kiriman=submission,
            defaults={
                'nilai': nilai,
                'komentar_guru': komentar,
            }
        )

        # Jika sudah ada, update nilainya
        if not created:
            grade_instance.nilai = nilai
            grade_instance.komentar_guru = komentar
            grade_instance.save()

        # 3. Kirim respon sukses
        return Response(
            {
                "detail": "Nilai berhasil disimpan atau diperbarui.", 
                "nilai": grade_instance.nilai, 
                "komentar": grade_instance.komentar_guru,
                "submission_id": submission.id
            }, 
            status=status.HTTP_200_OK
        )

# --- ATTENDANCE VIEWSET ---
class AttendanceViewSet(viewsets.ModelViewSet):
    """
    Menyediakan operasi CRUD untuk Absensi (Attendance).
    Guru: CRUD. Siswa: R (hanya miliknya).
    """
    serializer_class = AttendanceSerializer
    
    def get_permissions(self):
        """Menetapkan izin berdasarkan aksi."""
        # Hanya Guru/Admin yang bisa CREATE/UPDATE/DELETE Absensi
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            self.permission_classes = [IsTeacherOrAdmin]
        # Siswa/Admin bisa READ
        else:
            self.permission_classes = [permissions.IsAuthenticated]
        return super().get_permissions()

    def get_queryset(self):
        """Filter queryset: Guru melihat semua, Siswa hanya melihat miliknya."""
        user = self.request.user
        queryset = Attendance.objects.all().select_related('siswa').order_by('-tanggal')

        if user.is_superuser:
            # Guru/Admin melihat semua
            return queryset
        else:
            # Siswa hanya melihat absensi miliknya
            return queryset.filter(siswa=user)

    def perform_create(self, serializer):
        """Secara otomatis mengisi field 'siswa' jika tidak disediakan."""
        # Asumsi: Guru mengirimkan ID siswa dalam data POST
        # Jika tidak ada logika khusus, biarkan serializer handle.
        # Jika Anda perlu memastikan siswa adalah non-superuser, lakukan validasi di sini.
        serializer.save()

# --- USER VIEWSET (Untuk mendapatkan data siswa/guru) ---
class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Menyediakan data User (Siswa/Guru). Hanya READ-ONLY.
    """
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Guru/Admin melihat semua user. Siswa hanya melihat dirinya."""
        user = self.request.user
        if user.is_superuser:
            # Guru/Admin melihat semua user (kecuali diri mereka sendiri jika perlu)
            return User.objects.all().order_by('username')
        else:
            # Siswa hanya melihat data dirinya sendiri
            return User.objects.filter(id=user.id)

    @action(detail=False, methods=['get'])
    def students(self, request):
        """Endpoint untuk mendapatkan daftar semua siswa (non-superuser)."""
        queryset = User.objects.filter(is_superuser=False).order_by('username')
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
