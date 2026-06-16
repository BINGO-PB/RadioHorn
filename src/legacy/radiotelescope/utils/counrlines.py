import os

from tabulate import tabulate

# Format output as a table



def count_lines_in_py_files(base_path="."):
    """
    Counts lines in all .py files within the specified directory and subdirectories.

    Args:
        base_path (str): The base directory to start searching for .py files.

    Returns:
        dict: A dictionary with file paths as keys and line counts as values.
    """
    line_counts = {}
    for root, _, files in os.walk(base_path):
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                with open(file_path, encoding="utf-8") as f:
                    line_counts[file_path] = sum(1 for _ in f)
    return line_counts

# Generate and print the report
base_directory = "./radiotelescope"  # Change to your desired directory
line_counts = count_lines_in_py_files(base_directory)

# Display the results
for file_path, line_count in line_counts.items():
    print(tabulate(line_counts.items(), headers=["File", "Line Count"]))

# Save to a file (optional)
with open("line_count_report.txt", "w") as report_file:
    for file_path, line_count in line_counts.items():
        report_file.write(f"{file_path}: {line_count} lines\n")
