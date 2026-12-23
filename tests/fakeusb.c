/* a stand-in for the adapter, for the tests */
#include <string.h>
#include <unistd.h>
unsigned char fake_report[37]; int fake_code;
int libusb_interrupt_transfer(void *d, unsigned char end, unsigned char *data, int length, int *done, unsigned int timeout) {
    (void)d; (void)timeout; if (!(end & 0x80)) { *done = length; return 0; }
    usleep(1000); if (length > 37) length = 37; memcpy(data, fake_report, length); *done = fake_code ? 0 : length; return fake_code;
}
