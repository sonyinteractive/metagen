from qtpy import QtWidgets, QtCore
import csv

from Core import settings


class DatabaseViewer(QtWidgets.QWidget):
    SIG_USER_UPDATE = QtCore.Signal()
    SIG_LOG = QtCore.Signal(str)

    def __init__(self, parent = None):
        super().__init__()
        # Keep a copy of the data unedited, as what's shown in the table is restructured for readability
        self.raw_data: dict = {}

        self.info_layout = QtWidgets.QVBoxLayout(self)
        self.info_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.info_layout.setContentsMargins(0, 0, 0, 0)

        self.info_table = QtWidgets.QTableWidget()
        self.info_table.verticalHeader().hide()
        self.info_table.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.info_table.verticalHeader().setSizePolicy(QtWidgets.QSizePolicy.Policy.Minimum, QtWidgets.QSizePolicy.Policy.Minimum)
        self.info_table.setColumnCount(2)
        self.info_table.horizontalHeader().hide()
        self.info_table.horizontalHeader().setStretchLastSection(True)  # Disable to allow custom sizing
        self.info_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.info_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.AllEditTriggers)
        self.info_table.horizontalHeader().setDefaultSectionSize(round(self.info_table.horizontalHeader().defaultSectionSize() * 1.5))
        self.info_table.cellChanged.connect(self.SIG_USER_UPDATE.emit)
        self.info_table.setVisible(False)  # Hide table initially as it won't have data to show
        self.info_layout.addWidget(self.info_table)

        # Create a starter message to indicate instructions to populate the view
        self.starting_message = QtWidgets.QLabel("No Project Active. Please Open a Project to populate this view")
        self.info_layout.addWidget(self.starting_message)

    def PopulateDatabaseView(self, data: dict = None):
        """
        Populates the details table, creating items for the detail name and value. If 'data' is not provided, leave
        the value column blank
        """
        if data:
            self.raw_data = data
        else:    
            self.raw_data = settings.active_project_data["TitleDetails"]

        # Hide the starting screen
        self.starting_message.setVisible(False)
        self.info_table.setVisible(True)

        self.info_table.blockSignals(True)
        self.info_table.clear()
        self.info_table.setRowCount(0)
        
        for name, value in self.raw_data.items():
            self.info_table.insertRow(self.info_table.rowCount())

            # Create the name item
            new_item = QtWidgets.QTableWidgetItem()
            new_item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
            new_item.setFlags(new_item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.info_table.setItem(self.info_table.rowCount()-1, 0, new_item)

            new_input_item = QtWidgets.QTableWidgetItem()
            new_input_item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignTop)
            self.info_table.setItem(self.info_table.rowCount()-1, 1, new_input_item)

            # Set the name text
            new_item.setText(name)

            # Set the input text
            #@TODO: Subclass the table widget and set the editor delegate to QTextEdit
            self.ShowData(value, new_input_item)
                
        self.info_table.blockSignals(False)
        self.info_table.resizeRowsToContents()

    def GetAll(self) -> dict:
        """ Build a dict from all inputs and their names and return it """
        return self.raw_data
    
    def ShowData(self, data: any, table_item: QtWidgets.QTableWidgetItem):
        """ Based on the data provided, change how it is rendered to better visualize it """
        
        if type(data) in (str, int, float):
            # Simple string or numeric type
            table_item.setText(str(data))

        elif type(data) == list:
            if len(data) > 0:

                if type(data[0]) == str:
                    # Simple list
                    table_item.setText("\n".join(data))

                elif type(data[0]) == dict:
                    # List of dicts with keys and values
                    items = []
                    for item in data:
                        item_strings = []
                        for item_name, item_value in item.items():
                            item_strings.append(f"{item_name}: {item_value}")
                        items.append(", ".join(item_strings))

                    table_item.setText("\n".join(items))
                else:
                    print("Unknown list data:", data)
        else:
            print("Unknown data:", data)
                            
