# reports_handler.py
import json
import csv
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

class Role(Enum):
    STUDENT = "Student"
    TEACHER = "Teacher"

class TemperatureStatus(Enum):
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"
    NO_TEMP = "no_temp"

@dataclass
class HealthReport:
    user_id: str
    name: str
    role: str
    department: str
    temperature: Optional[float]
    symptoms: str
    report_date: datetime
    
    def get_temperature_status(self) -> str:
        """Determine temperature status category"""
        if self.temperature is None:
            return TemperatureStatus.NO_TEMP.value
        elif self.temperature >= 37.5:
            return TemperatureStatus.HIGH.value
        elif self.temperature >= 36.0:
            return TemperatureStatus.NORMAL.value
        else:
            return TemperatureStatus.LOW.value
    
    def has_symptoms(self) -> bool:
        """Check if report has symptoms"""
        return bool(self.symptoms and self.symptoms.strip())


class ReportsHandler:
    def __init__(self):
        self.reports: List[HealthReport] = []
        self.departments: List[str] = []
    
    def load_from_json(self, json_data: List[Dict[str, Any]]) -> None:
        """Load reports from JSON data"""
        self.reports = []
        departments_set = set()
        
        for item in json_data:
            # Parse date
            report_date = None
            if item.get('report_date'):
                if isinstance(item['report_date'], str):
                    try:
                        report_date = datetime.strptime(item['report_date'], '%Y-%m-%d')
                    except:
                        try:
                            report_date = datetime.strptime(item['report_date'], '%B %d, %Y')
                        except:
                            report_date = None
                elif isinstance(item['report_date'], datetime):
                    report_date = item['report_date']
            
            # Parse temperature
            temp = item.get('temperature')
            if temp:
                try:
                    if isinstance(temp, str):
                        temp = float(temp.replace('°C', '').strip())
                    else:
                        temp = float(temp)
                except (ValueError, TypeError):
                    temp = None
            
            report = HealthReport(
                user_id=str(item.get('user_id', '')),
                name=str(item.get('name', '-')),
                role=str(item.get('role', '')),
                department=str(item.get('department', '-')),
                temperature=temp,
                symptoms=str(item.get('symptoms', '')),
                report_date=report_date
            )
            
            self.reports.append(report)
            
            # Add department to set
            if report.department and report.department != '-':
                departments_set.add(report.department)
        
        self.departments = sorted(list(departments_set))
    
    def filter_reports(self, 
                      role: str = 'all',
                      department: str = 'all',
                      temperature: str = 'all',
                      symptoms: str = 'all',
                      search_term: str = '') -> List[HealthReport]:
        """Filter reports based on criteria"""
        filtered = []
        
        for report in self.reports:
            # Role filter
            if role != 'all' and report.role != role:
                continue
            
            # Department filter
            if department != 'all' and report.department != department:
                continue
            
            # Temperature filter
            if temperature != 'all':
                if temperature == 'high' and not (report.temperature and report.temperature >= 37.5):
                    continue
                elif temperature == 'normal' and not (report.temperature and 36.0 <= report.temperature < 37.5):
                    continue
                elif temperature == 'low' and not (report.temperature and report.temperature < 36.0):
                    continue
                elif temperature == 'no_temp' and report.temperature is not None:
                    continue
            
            # Symptoms filter
            if symptoms != 'all':
                has_symptoms = report.has_symptoms()
                if symptoms == 'with_symptoms' and not has_symptoms:
                    continue
                elif symptoms == 'no_symptoms' and has_symptoms:
                    continue
            
            # Search filter
            if search_term:
                search_lower = search_term.lower()
                searchable_fields = [
                    report.user_id.lower(),
                    report.name.lower(),
                    report.symptoms.lower()
                ]
                if not any(search_lower in field for field in searchable_fields):
                    continue
            
            filtered.append(report)
        
        return filtered
    
    def group_by_month(self, reports: List[HealthReport]) -> Dict[str, List[HealthReport]]:
        """Group reports by month and year"""
        grouped = {}
        
        for report in reports:
            if report.report_date:
                month_key = report.report_date.strftime('%B %Y')
            else:
                month_key = 'No Date'
            
            if month_key not in grouped:
                grouped[month_key] = []
            grouped[month_key].append(report)
        
        # Sort months chronologically
        sorted_months = {}
        dated_items = {k: v for k, v in grouped.items() if k != 'No Date'}
        no_date_items = grouped.get('No Date', [])
        
        # Sort dated items
        if dated_items:
            # Convert month names to sortable format
            month_items = []
            for month_str, reports_list in dated_items.items():
                try:
                    date_obj = datetime.strptime(month_str, '%B %Y')
                    month_items.append((date_obj, month_str, reports_list))
                except:
                    month_items.append((datetime.min, month_str, reports_list))
            
            month_items.sort(key=lambda x: x[0])
            for _, month_str, reports_list in month_items:
                sorted_months[month_str] = reports_list
        
        # Add No Date at the end if exists
        if no_date_items:
            sorted_months['No Date'] = no_date_items
        
        return sorted_months
    
    def get_stats(self, reports: List[HealthReport] = None) -> Dict[str, Any]:
        """Get statistics for reports"""
        if reports is None:
            reports = self.reports
        
        stats = {
            'total': len(reports),
            'students': 0,
            'teachers': 0,
            'high_temp': 0,
            'normal_temp': 0,
            'low_temp': 0,
            'no_temp': 0,
            'with_symptoms': 0,
            'no_symptoms': 0,
            'departments': {}
        }
        
        for report in reports:
            # Count roles
            if report.role == Role.STUDENT.value:
                stats['students'] += 1
            elif report.role == Role.TEACHER.value:
                stats['teachers'] += 1
            
            # Count temperature status
            temp_status = report.get_temperature_status()
            if temp_status == TemperatureStatus.HIGH.value:
                stats['high_temp'] += 1
            elif temp_status == TemperatureStatus.NORMAL.value:
                stats['normal_temp'] += 1
            elif temp_status == TemperatureStatus.LOW.value:
                stats['low_temp'] += 1
            else:
                stats['no_temp'] += 1
            
            # Count symptoms
            if report.has_symptoms():
                stats['with_symptoms'] += 1
            else:
                stats['no_symptoms'] += 1
            
            # Count by department
            dept = report.department
            if dept in stats['departments']:
                stats['departments'][dept] += 1
            else:
                stats['departments'][dept] = 1
        
        return stats


class ReportsPrinter:
    """Class for printing reports in various formats"""
    
    @staticmethod
    def print_console_table(reports: List[HealthReport], title: str = "Health Reports") -> None:
        """Print reports as a formatted table in console"""
        if not reports:
            print(f"\n{title}")
            print("No records found.")
            return
        
        # Table headers
        headers = ["ID", "Name", "Role", "Department", "Temp", "Symptoms", "Date"]
        col_widths = [10, 20, 10, 15, 8, 25, 15]
        
        print(f"\n{'='*60}")
        print(f"{title:^60}")
        print(f"{'='*60}")
        
        # Print headers
        header_row = ""
        for i, header in enumerate(headers):
            header_row += f"{header:<{col_widths[i]}}"
        print(header_row)
        print("-" * sum(col_widths))
        
        # Print rows
        for report in reports:
            # Truncate long fields
            name = report.name[:18] + ".." if len(report.name) > 20 else report.name
            symptoms = report.symptoms[:23] + ".." if len(report.symptoms) > 25 else report.symptoms
            
            # Format temperature with color indicators
            temp_str = "-"
            if report.temperature is not None:
                if report.temperature >= 37.5:
                    temp_str = f"{report.temperature}°C 🔴"
                elif report.temperature >= 36.0:
                    temp_str = f"{report.temperature}°C 🟢"
                else:
                    temp_str = f"{report.temperature}°C 🔵"
            
            # Format date
            date_str = "-"
            if report.report_date:
                date_str = report.report_date.strftime("%b %d, %Y")
            
            row_data = [
                report.user_id[:8] + ".." if len(report.user_id) > 10 else report.user_id,
                name,
                report.role[:8],
                report.department[:13] + ".." if len(report.department) > 15 else report.department,
                temp_str,
                symptoms if symptoms else "-",
                date_str
            ]
            
            row = ""
            for i, data in enumerate(row_data):
                row += f"{data:<{col_widths[i]}}"
            print(row)
        
        print(f"{'='*60}")
        print(f"Total records: {len(reports)}")
    
    @staticmethod
    def print_stats(stats: Dict[str, Any]) -> None:
        """Print statistics in a formatted way"""
        print("\n📊 HEALTH REPORT STATISTICS")
        print("=" * 40)
        
        print(f"\n📈 Overview:")
        print(f"  Total Reports: {stats['total']}")
        print(f"  Students: {stats['students']}")
        print(f"  Teachers: {stats['teachers']}")
        
        print(f"\n🌡️ Temperature Analysis:")
        print(f"  High (≥37.5°C): {stats['high_temp']}")
        print(f"  Normal (36-37.4°C): {stats['normal_temp']}")
        print(f"  Low (<36°C): {stats['low_temp']}")
        print(f"  No Temperature: {stats['no_temp']}")
        
        print(f"\n🤒 Symptoms Analysis:")
        print(f"  With Symptoms: {stats['with_symptoms']}")
        print(f"  No Symptoms: {stats['no_symptoms']}")
        
        if stats['departments']:
            print(f"\n🏫 Department Breakdown:")
            for dept, count in sorted(stats['departments'].items(), key=lambda x: x[1], reverse=True):
                print(f"  {dept}: {count}")
        
        print("=" * 40)
    
    @staticmethod
    def print_grouped_by_month(grouped_reports: Dict[str, List[HealthReport]]) -> None:
        """Print reports grouped by month"""
        for month, reports in grouped_reports.items():
            print(f"\n📅 {month}")
            print("-" * 60)
            
            if not reports:
                print("No records for this month")
                continue
            
            # Print monthly stats
            handler = ReportsHandler()
            handler.reports = reports
            month_stats = handler.get_stats()
            
            print(f"Records: {month_stats['total']} | "
                  f"High Temp: {month_stats['high_temp']} | "
                  f"With Symptoms: {month_stats['with_symptoms']}")
            
            # Print first few records for the month
            for report in reports[:5]:  # Show only first 5 per month in summary
                temp_str = f"{report.temperature}°C" if report.temperature else "-"
                symptoms_summary = report.symptoms[:30] + "..." if len(report.symptoms) > 30 else report.symptoms
                
                print(f"  {report.user_id}: {report.name} ({report.role}) - "
                      f"Temp: {temp_str} - "
                      f"Symptoms: {symptoms_summary if symptoms_summary else '-'}")
            
            if len(reports) > 5:
                print(f"  ... and {len(reports) - 5} more records")
    
    @staticmethod
    def export_to_csv(reports: List[HealthReport], filename: str = "health_reports.csv") -> None:
        """Export reports to CSV file"""
        if not reports:
            print("No reports to export")
            return
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['user_id', 'name', 'role', 'department', 'temperature', 
                         'temperature_status', 'symptoms', 'has_symptoms', 'report_date']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for report in reports:
                writer.writerow({
                    'user_id': report.user_id,
                    'name': report.name,
                    'role': report.role,
                    'department': report.department,
                    'temperature': report.temperature,
                    'temperature_status': report.get_temperature_status(),
                    'symptoms': report.symptoms,
                    'has_symptoms': report.has_symptoms(),
                    'report_date': report.report_date.strftime('%Y-%m-%d') if report.report_date else ''
                })
        
        print(f"✅ Exported {len(reports)} records to {filename}")
    
    @staticmethod
    def export_to_json(reports: List[HealthReport], filename: str = "health_reports.json") -> None:
        """Export reports to JSON file"""
        if not reports:
            print("No reports to export")
            return
        
        data = []
        for report in reports:
            data.append({
                'user_id': report.user_id,
                'name': report.name,
                'role': report.role,
                'department': report.department,
                'temperature': report.temperature,
                'temperature_status': report.get_temperature_status(),
                'symptoms': report.symptoms,
                'has_symptoms': report.has_symptoms(),
                'report_date': report.report_date.strftime('%Y-%m-%d %H:%M:%S') if report.report_date else None
            })
        
        with open(filename, 'w', encoding='utf-8') as jsonfile:
            json.dump(data, jsonfile, indent=2, ensure_ascii=False)
        
        print(f"✅ Exported {len(reports)} records to {filename}")


# Example usage function
def main_example():
    """Example usage of the ReportsHandler and ReportsPrinter"""
    
    # Sample data (in a real scenario, this would come from a database or API)
    sample_data = [
        {
            "user_id": "S001",
            "name": "John Doe",
            "role": "Student",
            "department": "Computer Science",
            "temperature": 37.8,
            "symptoms": "Fever, cough, headache",
            "report_date": "2024-01-15"
        },
        {
            "user_id": "T001",
            "name": "Jane Smith",
            "role": "Teacher",
            "department": "Mathematics",
            "temperature": 36.5,
            "symptoms": "",
            "report_date": "2024-01-15"
        },
        {
            "user_id": "S002",
            "name": "Alice Johnson",
            "role": "Student",
            "department": "Physics",
            "temperature": 35.8,
            "symptoms": "Fatigue",
            "report_date": "2024-01-16"
        }
    ]
    
    # Create handler and load data
    handler = ReportsHandler()
    handler.load_from_json(sample_data)
    
    # Print all reports
    ReportsPrinter.print_console_table(handler.reports, "All Health Reports")
    
    # Print statistics
    stats = handler.get_stats()
    ReportsPrinter.print_stats(stats)
    
    # Filter reports
    print("\n🔍 FILTERED REPORTS (Students only):")
    filtered = handler.filter_reports(role='Student')
    ReportsPrinter.print_console_table(filtered, "Student Reports")
    
    # Group by month
    print("\n📅 REPORTS GROUPED BY MONTH:")
    grouped = handler.group_by_month(handler.reports)
    ReportsPrinter.print_grouped_by_month(grouped)
    
    # Export to files
    ReportsPrinter.export_to_csv(handler.reports, "sample_reports.csv")
    ReportsPrinter.export_to_json(handler.reports, "sample_reports.json")


if __name__ == "__main__":
    main_example()