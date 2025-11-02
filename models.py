from django.db import models
from django.conf import settings
from django.contrib.auth.models import User # Asumsi Anda masih menggunakan Django's default User model

# Gunakan setting AUTH_USER_MODEL untuk konsistensi di ForeignKey
User = settings.AUTH_USER_MODEL

# Model Tugas (Task)
class Task(models.Model):
    # Menggunakan User sebagai ForeignKey (Asumsi Guru)
    guru = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tugas_dibuat') 
    judul = models.CharField(max_length=255)
    deskripsi = models.TextField()
    mata_pelajaran = models.CharField(max_length=100)
    batas_waktu = models.DateField()
    
    class Meta:
        verbose_name_plural = "Tugas"

    def __str__(self):
        return self.judul

# Model Absensi (Attendance)
class Attendance(models.Model):
    siswa = models.ForeignKey(User, on_delete=models.CASCADE, related_name='absensi_siswa')
    tanggal = models.DateField()
    STATUS_CHOICES_ABSENSI = [
        ('H', 'Hadir'),
        ('S', 'Sakit'),
        ('I', 'Izin'),
        ('A', 'Alpha'),
    ]
    status = models.CharField(max_length=1, choices=STATUS_CHOICES_ABSENSI) # Diubah max_length ke 1
    
    class Meta:
        unique_together = (('siswa', 'tanggal'),)
        verbose_name_plural = "Absensi"
        
    def __str__(self):
        return f"{self.siswa.username} - {self.tanggal} ({self.status})"

# Model Pengiriman Tugas (TaskSubmission)
class TaskSubmission(models.Model):
    tugas = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='kiriman')
    siswa = models.ForeignKey(User, on_delete=models.CASCADE, related_name='pengiriman_tugas')
    konten_jawaban = models.TextField()
    file_jawaban = models.FileField(upload_to='submissions/', null=True, blank=True)
    tanggal_pengiriman = models.DateTimeField(auto_now_add=True)
    
    # Status Penilaian ini sekarang menjadi REDUNDANT jika ada model Grade.
    # Kita HAPUS status_penilaian karena keberadaan object Grade atau nilai di Grade
    # sudah menjadi indikator status.

    class Meta:
        unique_together = (('tugas', 'siswa'),)
        verbose_name_plural = "Pengiriman Tugas"

    def __str__(self):
        return f"Pengiriman {self.tugas.judul} oleh {self.siswa.username}"

# Model Penilaian (Grade)
class Grade(models.Model):
    # Relasi OneToOne ke pengiriman tugas (TaskSubmission)
    tugas_kiriman = models.OneToOneField(
        TaskSubmission, 
        on_delete=models.CASCADE, 
        related_name='grade',
        # Mengubah nama field untuk lebih jelas bahwa ini adalah kiriman yang dinilai
    )
    # HAPUS field siswa karena sudah melekat di tugas_kiriman.siswa

    nilai = models.IntegerField() # Nilai 0-100
    komentar_guru = models.TextField(blank=True, null=True)
    tanggal_penilaian = models.DateField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Penilaian Tugas"
        
    def __str__(self):
        # Mengambil siswa dan judul tugas melalui relasi OneToOne
        siswa_username = self.tugas_kiriman.siswa.username
        judul_tugas = self.tugas_kiriman.tugas.judul
        return f"Nilai {siswa_username} untuk {judul_tugas}: {self.nilai}"