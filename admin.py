from django.contrib import admin
from .models import Task, Attendance, TaskSubmission, Grade
from django.utils.html import format_html

# --- 1. TaskSubmission Admin ---
class TaskSubmissionAdmin(admin.ModelAdmin):
    # Callable untuk status penilaian
    def status_nilai(self, obj):
        if hasattr(obj, 'grade'):
            return format_html('<span style="color: green; font-weight: bold;">Dinilai ({})</span>', obj.grade.nilai)
        return format_html('<span style="color: red;">Belum Dinilai</span>')
    
    status_nilai.short_description = 'Status Nilai'
    status_nilai.admin_order_field = 'grade__nilai' 

    # KOREKSI: Menggunakan nama field yang sesuai dengan model
    list_display = (
        'tugas', 
        'siswa', 
        'tanggal_pengiriman', # Menggantikan 'dikirim_pada'
        'status_nilai'        
    ) 
    
    list_filter = (
        'tugas', 
        'tanggal_pengiriman'
    ) 
    
    search_fields = ('siswa__username', 'tugas__judul')


# --- 2. Grade Admin ---
class GradeAdmin(admin.ModelAdmin):
    # Callable untuk mendapatkan tugas dan siswa dari TaskSubmission
    def tugas_dinilai(self, obj):
        return obj.tugas_kiriman.tugas.judul
    tugas_dinilai.short_description = 'Tugas'
    tugas_dinilai.admin_order_field = 'tugas_kiriman__tugas__judul'
    
    def siswa_penilai(self, obj):
        return obj.tugas_kiriman.siswa.username
    siswa_penilai.short_description = 'Siswa'
    siswa_penilai.admin_order_field = 'tugas_kiriman__siswa__username'

    # KOREKSI: Menggunakan nama field yang sesuai dengan model
    list_display = (
        'tugas_dinilai',    
        'siswa_penilai',    
        'nilai',            
        'tanggal_penilaian' 
    )
    
    list_filter = (
        'tanggal_penilaian', 
        'tugas_kiriman__tugas' # Filter by Task object
    )
    
    search_fields = ('tugas_kiriman__siswa__username', 'tugas_kiriman__tugas__judul')


# --- 3. Task Admin ---
class TaskAdmin(admin.ModelAdmin):
    list_display = ('judul', 'mata_pelajaran', 'guru', 'batas_waktu')
    list_filter = ('mata_pelajaran', 'guru')
    search_fields = ('judul', 'guru__username')


# --- 4. Attendance Admin (Perbaikan untuk E108 & E116) ---
class AttendanceAdmin(admin.ModelAdmin):
    # ASUMSI: Nama field untuk guru/admin pencatat adalah 'dicatat_oleh' di model.
    # Jika TIDAK ADA field itu, hapus dua baris terakhir di list_display/list_filter.
    # Jika ada, biarkan seperti ini:
    list_display = (
        'siswa', 
        'tanggal', 
        'status', 
         
    )
    list_filter = (
        'tanggal', 
        'status', 
        
    )
    search_fields = ('siswa__username', 'dicatat_oleh__username') 


# --- 5. Register Models ---
# PASTIKAN SEMUA TIDAK DIKOMENTARI
admin.site.register(Task, TaskAdmin) 
admin.site.register(Attendance, AttendanceAdmin)

admin.site.register(TaskSubmission, TaskSubmissionAdmin)
admin.site.register(Grade, GradeAdmin)