from rest_framework import serializers
from django.contrib.auth import get_user_model 
from .models import Task, Attendance, TaskSubmission, Grade
from rest_framework.validators import UniqueTogetherValidator

User = get_user_model() # Praktik terbaik untuk mendapatkan model User

# --- User Serializer ---
class UserSerializer(serializers.ModelSerializer):
    """Serializer dasar untuk model User, termasuk peran (role)."""
    role = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'role']
        read_only_fields = fields

    def get_role(self, obj):
        if obj.is_superuser:
            return 'Admin/Guru' # Asumsi: superuser = Guru/Admin
        return 'Siswa'

# --- Task Serializer ---
class TaskSerializer(serializers.ModelSerializer):
    """Serializer untuk Task (termasuk detail guru)."""
    guru = UserSerializer(read_only=True) 
    
    class Meta:
        model = Task
        fields = ['id', 'judul', 'deskripsi', 'mata_pelajaran', 'guru', 'batas_waktu']
        # Read-only fields tidak diperlukan karena 'guru' sudah didefinisikan read_only di atas.
        
# --- Task Serializer Lite (Digunakan dalam TaskSubmission) ---
class TaskLiteSerializer(serializers.ModelSerializer):
    """Serializer ringkas untuk Task."""
    guru = UserSerializer(read_only=True)
    class Meta:
        model = Task
        fields = ('id', 'judul', 'mata_pelajaran', 'batas_waktu', 'guru')

# --- Grade Serializer (Untuk output/read) ---
class GradeSerializer(serializers.ModelSerializer):
    """Serializer untuk menampilkan data Grade (Penilaian) yang sudah tersimpan."""
    class Meta:
        model = Grade
        fields = ('id', 'nilai', 'komentar_guru', 'tanggal_penilaian')

# --- TaskSubmission Serializer ---
class TaskSubmissionSerializer(serializers.ModelSerializer):
    """Serializer untuk TaskSubmission, termasuk detail tugas, siswa, dan hasil penilaian."""
    siswa = UserSerializer(read_only=True)
    tugas = TaskLiteSerializer(read_only=True)
    # Gunakan source='grade' karena relasi OneToOneField bernama 'grade' di model TaskSubmission
    nilai_tugas = GradeSerializer(source='grade', read_only=True) 

    class Meta:
        model = TaskSubmission
        fields = (
            'id', 'tugas', 'siswa', 'konten_jawaban', 'file_jawaban', 
            'tanggal_pengiriman', 'nilai_tugas'
        )
        # Menghapus 'status_penilaian' karena field tersebut dihapus dari models.py
        read_only_fields = ['siswa', 'tanggal_pengiriman', 'nilai_tugas']
        
        validators = [
            UniqueTogetherValidator(
                queryset=TaskSubmission.objects.all(),
                fields=['tugas', 'siswa'],
                message="Anda sudah mengirimkan tugas ini. Pengiriman tugas hanya diperbolehkan satu kali."
            )
        ]

    def create(self, validated_data):
        """Secara otomatis mengisi field 'siswa' dengan user yang sedang login."""
        user = self.context['request'].user
        # Ketika Siswa POST, mereka mengirim 'tugas_id', 'konten_jawaban', dll.
        # Field 'siswa' diisi otomatis dari request.user
        validated_data['siswa'] = user
        return super().create(validated_data)

# --- GRADE SUBMISSION SERIALIZER (Untuk input/write Guru - Endpoint POST /api/penilaian/) ---
class GradeSubmissionSerializer(serializers.Serializer):
    """
    Serializer KHUSUS untuk menerima data penilaian (POST) dari Guru.
    Karena model Grade memiliki relasi OneToOne ke TaskSubmission, kita memerlukan ID pengiriman atau ID Tugas & Siswa.
    
    Kita menggunakan ID Tugas dan ID Siswa (sesuai kebutuhan frontend) untuk mencari TaskSubmission di View.
    """
    task_id = serializers.IntegerField(write_only=True) # ID Tugas yang dinilai
    siswa_id = serializers.IntegerField(write_only=True) # ID Siswa yang dinilai
    nilai = serializers.IntegerField(min_value=0, max_value=100)
    komentar_guru = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, data):
        """Memastikan tugas, siswa, dan TaskSubmission yang relevan ada."""
        try:
            task = Task.objects.get(id=data['task_id'])
            user = User.objects.get(id=data['siswa_id'])
        except Task.DoesNotExist:
            raise serializers.ValidationError("Task ID tidak valid.")
        except User.DoesNotExist:
            raise serializers.ValidationError("Siswa ID tidak valid.")
        
        # Opsi: Secara opsional memastikan TaskSubmission sudah ada
        # try:
        #     TaskSubmission.objects.get(tugas=task, siswa=user)
        # except TaskSubmission.DoesNotExist:
        #     raise serializers.ValidationError("Task Submission tidak ditemukan untuk siswa ini.")
            
        return data

# --- Attendance Serializer ---
class AttendanceSerializer(serializers.ModelSerializer):
    """Serializer untuk Absensi."""
    # PERBAIKAN KONSISTENSI: Gunakan UserSerializer(read_only=True) untuk 'siswa'
    siswa = UserSerializer(read_only=True)
    
    class Meta:
        model = Attendance
        fields = ['id', 'siswa', 'tanggal', 'status']
        # Pastikan Anda mengelola pengisian field 'siswa' di viewset
