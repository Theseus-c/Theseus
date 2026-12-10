FROM librenms/librenms:22.1.0

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R librenms:librenms /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN apk add --no-cache --virtual .build-deps \
    $PHPIZE_DEPS \
    && apk add --no-cache \
    linux-headers \
    && apk add vim php7-dev gcc musl-dev make autoconf \
    && pecl install xdebug-3.1.6 \
    && apk add php7-pcntl \
    && apk del .build-deps

# Configure PHP for xdebug coverage
RUN echo "zend_extension=/usr/lib/php7/modules/xdebug.so" >> /etc/php7/php.ini \
    && echo "xdebug.mode=coverage" >> /etc/php7/conf.d/xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /etc/php7/conf.d/xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /etc/php7/conf.d/xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /etc/php7/conf.d/xdebug.ini

# Set proper permissions
RUN chown -R librenms:librenms /var/www/html/*.php

EXPOSE 8000
